import html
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
    "Content-Type": "application/json",
}
BASE_URL = "https://shikimori.io"


def get_json(url):
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8"))


def post_graphql(query, variables):
    payload = json.dumps({"query": query, "variables": variables}).encode("utf-8")
    req = urllib.request.Request(f"{BASE_URL}/api/graphql", data=payload, headers=HEADERS, method="POST")
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8"))


def fetch_genres():
    nick = urllib.parse.quote(SHIKI_NICKNAME)
    user = get_json(f"{BASE_URL}/api/users/{nick}?is_nickname=1")
    user_id = user["id"]

    rates = get_json(f"{BASE_URL}/api/v2/user_rates?user_id={user_id}&target_type=Anime&status=completed")
    anime_ids = [str(r["target_id"]) for r in rates if r.get("target_id")]

    counts = Counter()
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
        data = post_graphql(query, {"ids": batch})
        for anime in data.get("data", {}).get("animes", []):
            for g in anime.get("genres", []):
                if ONLY_GENRES and g.get("kind") and g["kind"] != "genre":
                    continue
                label = g.get("russian") or g.get("name")
                if label:
                    counts[label] += 1
        time.sleep(0.35)

    return counts.most_common(TOP_N)


def build_svg(top_genres):
    width = 560
    row_h = 30
    height = max(len(top_genres) * row_h + 12, 48)
    max_val = top_genres[0][1] if top_genres else 1
    bar_x = 148
    max_bar_w = 355

    rows = []
    for idx, (name, count) in enumerate(top_genres):
        y = 8 + idx * row_h
        bar_w = max(8, round((count / max_val) * max_bar_w))
        grad = "url(#barTop)" if idx == 0 else "url(#barMid)"
        label_color = "#ffa247" if idx == 0 else "#ccd3e0"
        safe_name = html.escape(name)

        rows.append(
            f'<text x="4" y="{y + 15}" fill="{label_color}" font-size="13" font-weight="700">{safe_name}</text>'
            f'<rect x="{bar_x}" y="{y + 3}" width="{bar_w}" height="15" rx="7.5" fill="{grad}"/>'
            f'<text x="{width - 6}" y="{y + 15}" text-anchor="end" fill="#f6f8fc" font-size="12" font-weight="700">{count}</text>'
        )

    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">
  <defs>
    <linearGradient id="barTop" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="#ffa247" stop-opacity="0.45"/>
      <stop offset="100%" stop-color="#ffa247" stop-opacity="0.95"/>
    </linearGradient>
    <linearGradient id="barMid" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="#9288b0" stop-opacity="0.38"/>
      <stop offset="100%" stop-color="#b4aad0" stop-opacity="0.88"/>
    </linearGradient>
  </defs>
  <g font-family="Comfortaa, -apple-system, BlinkMacSystemFont, Segoe UI, sans-serif">
    {"".join(rows)}
  </g>
</svg>'''


if __name__ == "__main__":
    svg = build_svg(fetch_genres())
    with open("genres.svg", "w", encoding="utf-8") as f:
        f.write(svg)
