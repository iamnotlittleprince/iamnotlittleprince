import datetime, json, math, os, urllib.request
from xml.sax.saxutils import escape

QUERY = """query($login: String!) { user(login: $login) {
  repositories(first: 100, ownerAffiliations: OWNER, isFork: false, privacy: PUBLIC) {
    totalCount
    nodes { stargazerCount languages(first: 20) { edges { size node { name color } } } }
  }
  contributionsCollection { totalCommitContributions }
  pullRequests { totalCount }
} }"""


def fetch():
    body = json.dumps({"query": QUERY, "variables": {"login": os.environ["USERNAME"]}}).encode()
    req = urllib.request.Request("https://api.github.com/graphql", body,
                                 {"Authorization": "bearer " + os.environ["GITHUB_TOKEN"]})
    with urllib.request.urlopen(req) as res:
        data = json.load(res)
    if "errors" in data:
        raise SystemExit(data["errors"])
    return data["data"]["user"]


def text(x, y, value, color="#e6edf3", size=14, anchor="start"):
    return f'<text x="{x}" y="{y}" fill="{color}" font-size="{size}" text-anchor="{anchor}">{escape(str(value))}</text>'


def box(x, y, w, h):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="8" fill="#0b0d12" stroke="#d0d7de"/>'


def render(user):
    repos = user["repositories"]
    sizes, colors = {}, {}
    for repo in repos["nodes"]:
        for edge in repo["languages"]["edges"]:
            name = edge["node"]["name"]
            sizes[name] = sizes.get(name, 0) + edge["size"]
            colors[name] = edge["node"]["color"] or "#888888"
    top = sorted(sizes.items(), key=lambda item: item[1], reverse=True)[:4]
    total = sum(sizes.values()) or 1
    green = "#00e6a8"

    out = ['<svg xmlns="http://www.w3.org/2000/svg" width="800" height="470" viewBox="0 0 800 470" font-family="Segoe UI, Arial, sans-serif">',
           box(10, 10, 385, 355), box(405, 10, 385, 355), box(10, 375, 780, 85),
           text(30, 42, "Language radar", green), text(425, 42, "Top languages", green)]

    # Radar (square root scale, so small languages stay visible)
    cx, cy, radius = 202, 195, 95
    def point(i, r):
        angle = 2 * math.pi * i / max(len(top), 1) - math.pi / 2
        return cx + r * math.cos(angle), cy + r * math.sin(angle)
    def polygon(radii, fill, stroke):
        pts = " ".join("%.1f,%.1f" % point(i, r) for i, r in enumerate(radii))
        return f'<polygon points="{pts}" fill="{fill}" fill-opacity="0.25" stroke="{stroke}" stroke-width="1.5"/>'

    if len(top) >= 3:
        for level in range(1, 5):
            out.append(polygon([radius * level / 4] * len(top), "none", "#3a3f47"))
        biggest = top[0][1]
        out.append(polygon([radius * math.sqrt(s / biggest) for _, s in top], green, green))
        for i, (name, _) in enumerate(top):
            x, y = point(i, radius + 20)
            anchor = "middle" if abs(x - cx) < 10 else "start" if x > cx else "end"
            out.append(text(round(x), round(y + 4), name, size=12, anchor=anchor))
    else:
        out.append(text(cx, cy, "Needs at least 3 languages", anchor="middle"))
    out.append(text(30, 345, "Code share by language, square root scale", size=11))

    # Stacked bar and list
    x = 425.0
    shown = sum(s for _, s in top) or 1
    for name, size in top:
        width = 345 * size / shown
        out.append(f'<rect x="{x:.1f}" y="62" width="{width:.1f}" height="8" fill="{colors[name]}"/>')
        x += width
    for i, (name, size) in enumerate(top):
        y = 108 + i * 55
        pct = 100 * size / total
        out += [f'<circle cx="431" cy="{y - 5}" r="6" fill="{colors[name]}"/>',
                text(447, y, name), text(770, y, f"{pct:.1f}%", green, anchor="end"),
                f'<rect x="425" y="{y + 12}" width="345" height="4" fill="#22262e"/>',
                f'<rect x="425" y="{y + 12}" width="{345 * size / top[0][1]:.1f}" height="4" fill="{colors[name]}"/>']
    out.append(text(425, 345, f"updated on {datetime.date.today()}", size=11))

    stats = [("Repositories", repos["totalCount"]),
             ("Commits in the last year", user["contributionsCollection"]["totalCommitContributions"]),
             ("Pull requests", user["pullRequests"]["totalCount"]),
             ("Stars received", sum(r["stargazerCount"] for r in repos["nodes"]))]
    for i, (label, value) in enumerate(stats):
        x = 30 + i * 195
        out += [text(x, 405, label, size=12), text(x, 440, value, green, 22)]
    return "\n".join(out + ["</svg>"])


if __name__ == "__main__":
    with open("stats.svg", "w", encoding="utf-8") as f:
        f.write(render(fetch()))
