import json
import time
import urllib.parse
import urllib.request
from collections import Counter

# === НАСТРОЙКИ ===
SHIKI_NICKNAME = "Αrey"  # Замените на свой ник
TOP_N = 8                                 # Сколько жанров показывать
ONLY_GENRES = True                        # True = только жанры, False = жанры + темы и демография

HEADERS = {
    "User-Agent": "ShikiGenreStats/1.0",
    "Accept": "application/json",
    "Content-Type": "application/json",
}
START_URL = "https://shikimori.one"


def get_json(url):
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8")), resp.geturl()


def post_graphql(base_url, query, variables):
    payload = json.dumps({"query": query, "variables": variables}).encode("utf-8")
    req = urllib.request.Request(
        f"{base_url}/api/graphql",
        data=payload,
        headers=HEADERS,
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8"))


def css_escape(text):
    return str(text).replace("\\", "\\\\").replace('"', '\\"')


def fetch_genres():
    nick = urllib.parse.quote(SHIKI_NICKNAME)
    user, final_url = get_json(f"{START_URL}/api/users/{nick}?is_nickname=1")
    parsed = urllib.parse.urlparse(final_url)
    base_url = f"{parsed.scheme}://{parsed.netloc}"
    user_id = user["id"]

    anime_ids = []
    anime_scores = {}
    page = 1
    while True:
        rates, _ = get_json(
            f"{base_url}/api/v2/user_rates?user_id={user_id}&target_type=Anime&status=completed&limit=1000&page={page}"
        )
        if not rates:
            break
        for r in rates:
            tid = r.get("target_id")
            if tid:
                sid = str(tid)
                anime_ids.append(sid)
                anime_scores[sid] = r.get("score") or 0
        if len(rates) < 1000:
            break
        page += 1
        time.sleep(0.35)

    anime_ids = list(dict.fromkeys(anime_ids))
    if not anime_ids:
        raise RuntimeError("Список просмотренных аниме пуст или закрыт настройками приватности.")

    counts = Counter()
    score_sums = Counter()
    score_counts = Counter()

    query = """
    query($ids: String) {
      animes(ids: $ids, limit: 50) {
        id
        genres { russian name kind }
      }
    }
    """
    for i in range(0, len(anime_ids), 50):
        batch = ",".join(anime_ids[i : i + 50])
        data = post_graphql(base_url, query, {"ids": batch})
        if data.get("errors"):
            raise RuntimeError(f"Ошибка GraphQL: {data['errors']}")

        for anime in (data.get("data") or {}).get("animes") or []:
            aid = str(anime.get("id") or "")
            score = anime_scores.get(aid, 0)
            seen = set()
            for g in anime.get("genres") or []:
                kind = str(g.get("kind") or "").lower()
                if ONLY_GENRES and kind and kind != "genre":
                    continue
                label = g.get("russian") or g.get("name")
                if label and label not in seen:
                    seen.add(label)
                    counts[label] += 1
                    if score > 0:
                        score_sums[label] += score
                        score_counts[label] += 1
        time.sleep(0.35)

    if not counts:
        raise RuntimeError("Не удалось получить жанры от API Shikimori.")

    result = []
    for name, count in counts.most_common(TOP_N):
        avg = f"★ {score_sums[name] / score_counts[name]:.1f}" if score_counts[name] else "★ —"
        result.append((name, count, avg))
    return result


def build_css(top_genres):
    max_val = top_genres[0][1] if top_genres else 1
    lines = ["/* Auto-generated Shikimori genre stats */"]

    for idx, (name, count, avg) in enumerate(top_genres, start=1):
        pct = max(4, round((count / max_val) * 100, 1))
        lines.append(
            f".auto-genres .ag-row:nth-of-type({idx}) {{\n"
            f'  --g-name: "{css_escape(name)}";\n'
            f"  --g-width: {pct}%;\n"
            f'  --g-count: "{count}";\n'
            f'  --g-score: "{css_escape(avg)}";\n'
            f"}}"
        )

    if len(top_genres) < TOP_N:
        lines.append(f".auto-genres .ag-row:nth-of-type(n+{len(top_genres) + 1}) {{ display: none !important; }}")

    return "\n\n".join(lines) + "\n"


if __name__ == "__main__":
    css = build_css(fetch_genres())
    with open("genres.css", "w", encoding="utf-8") as f:
        f.write(css)
