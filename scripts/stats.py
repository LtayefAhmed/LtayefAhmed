"""Draws the profile stats card from the GitHub API, in dark and light.

Every number comes from GitHub's GraphQL API at run time; nothing is typed in by hand.
Usage: GITHUB_TOKEN=... PROFILE_USER=... python scripts/stats.py OUT_DIR
"""
import json
import os
import sys
import urllib.request
from html import escape
from pathlib import Path

USER = os.environ.get("PROFILE_USER", "LtayefAhmed")
TOKEN = os.environ["GITHUB_TOKEN"]
OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "dist")
# Markup and templates say little about the code someone writes: left out of the language share.
SKIP_LANGS = {"HTML", "CSS", "SCSS", "Less", "Blade", "Dockerfile", "Makefile", "Procfile", "Batchfile"}

QUERY = """
query($login: String!, $after: String) {
  user(login: $login) {
    contributionsCollection {
      totalCommitContributions
      totalRepositoriesWithContributedCommits
      contributionCalendar { totalContributions }
    }
    repositories(ownerAffiliations: OWNER, isFork: false, privacy: PUBLIC, first: 100, after: $after) {
      totalCount
      pageInfo { hasNextPage endCursor }
      nodes { name languages(first: 20) { edges { size node { name color } } } }
    }
  }
}"""


def gql(variables):
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": variables}).encode(),
        headers={"Authorization": f"bearer {TOKEN}", "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        body = json.load(r)
    if body.get("errors"):
        raise SystemExit(f"GitHub API error: {body['errors']}")
    return body["data"]["user"]


def collect():
    after, langs, colors, repos = None, {}, {}, None
    while True:
        u = gql({"login": USER, "after": after})
        cc = u["contributionsCollection"]
        page = u["repositories"]
        repos = page["totalCount"]
        for repo in page["nodes"]:
            if repo["name"].lower() == USER.lower():
                continue
            for e in repo["languages"]["edges"]:
                n = e["node"]["name"]
                if n in SKIP_LANGS:
                    continue
                langs[n] = langs.get(n, 0) + e["size"]
                colors[n] = e["node"]["color"] or "#8b949e"
        if not page["pageInfo"]["hasNextPage"]:
            break
        after = page["pageInfo"]["endCursor"]
    return {
        "contributions": cc["contributionCalendar"]["totalContributions"],
        "commits": cc["totalCommitContributions"],
        "repos": repos,
        "committed_to": cc["totalRepositoriesWithContributedCommits"],
        "langs": sorted(langs.items(), key=lambda kv: -kv[1]),
        "colors": colors,
    }


THEMES = {
    "dark": dict(bg="#0d1117", line="#30363d", ink="#e6edf3", muted="#8b949e", track="#21262d"),
    "light": dict(bg="#ffffff", line="#d0d7de", ink="#1f2328", muted="#59636e", track="#eaeef2"),
}
SANS = "Segoe UI, -apple-system, Helvetica, Arial, sans-serif"
MONO = "ui-monospace, SFMono-Regular, Consolas, Menlo, monospace"


def card(s, t):
    """600x400, the same 3:2 shape as the 3D graph it sits next to."""
    W, H = 600, 400
    total = sum(v for _, v in s["langs"]) or 1
    top = s["langs"][:5]
    rest = total - sum(v for _, v in top)
    parts = [(n, v, s["colors"][n]) for n, v in top] + ([("Other", rest, t["muted"])] if rest else [])
    figures = [
        (s["contributions"], "contributions, 12 months"),
        (s["commits"], "commits, 12 months"),
        (s["repos"], "public repositories"),
        (s["committed_to"], "repos with my commits"),
    ]
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}">',
         f'<rect x="1" y="1" width="{W - 2}" height="{H - 2}" rx="14" fill="{t["bg"]}" stroke="{t["line"]}" stroke-width="2"/>']
    for i, (num, label) in enumerate(figures):
        x, y = 34 + (i % 2) * 282, 70 + (i // 2) * 86
        o.append(f'<text x="{x}" y="{y}" font-family="{SANS}" font-size="44" font-weight="600" fill="{t["ink"]}">{num:,}</text>')
        o.append(f'<text x="{x}" y="{y + 28}" font-family="{SANS}" font-size="19" fill="{t["muted"]}">{escape(label)}</text>')
    o.append(f'<line x1="34" y1="208" x2="{W - 34}" y2="208" stroke="{t["line"]}" stroke-width="1.5"/>')
    x0, bw = 34, W - 68
    o.append(f'<text x="{x0}" y="242" font-family="{MONO}" font-size="15" letter-spacing="2.5" fill="{t["muted"]}">LANGUAGES · PUBLIC CODE</text>')
    o.append(f'<clipPath id="bar"><rect x="{x0}" y="256" width="{bw}" height="14" rx="7"/></clipPath>')
    o.append(f'<rect x="{x0}" y="256" width="{bw}" height="14" rx="7" fill="{t["track"]}"/>')
    x, g = x0, ['<g clip-path="url(#bar)">']
    for n, v, c in parts:
        w = bw * v / total
        g.append(f'<rect x="{x:.1f}" y="256" width="{w + 0.5:.1f}" height="14" fill="{c}"/>')
        x += w
    o += g + ["</g>"]
    for i, (n, v, c) in enumerate(parts):
        lx, ly = x0 + (i % 2) * 282, 308 + (i // 2) * 32
        o.append(f'<circle cx="{lx + 7}" cy="{ly - 6}" r="7" fill="{c}"/>')
        o.append(f'<text x="{lx + 24}" y="{ly}" font-family="{SANS}" font-size="19" fill="{t["ink"]}">{escape(n)}</text>')
        o.append(f'<text x="{lx + 250}" y="{ly}" text-anchor="end" font-family="{MONO}" font-size="17" fill="{t["muted"]}">{100 * v / total:.1f}%</text>')
    o.append("</svg>")
    return "\n".join(o)


if __name__ == "__main__":
    stats = collect()
    OUT.mkdir(parents=True, exist_ok=True)
    for mode, theme in THEMES.items():
        (OUT / f"stats-{mode}.svg").write_text(card(stats, theme), encoding="utf-8")
    print(json.dumps({k: v for k, v in stats.items() if k not in ("colors",)}, indent=1)[:600])
