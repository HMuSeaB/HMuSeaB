#!/usr/bin/env python3
"""Generate warm-paper rose-pink SVG profile cards and update Recent Writing."""

from __future__ import annotations

import html
import json
import os
import re
import sys
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

USERNAME = os.environ.get("GH_USERNAME", "HMuSeaB")
BLOG_SEARCH_URL = os.environ.get("BLOG_SEARCH_URL", "https://hmuseab.github.io/search.xml")
BLOG_BASE_URL = "https://hmuseab.github.io"

ROOT = Path(__file__).resolve().parents[2]
ASSETS_DIR = ROOT / "assets"
README_PATH = ROOT / "README.md"

# Warm-paper + dusty-rose palette
PALETTE = {
    "bg": "#FFFDF9",
    "card_bg": "#FFFBF7",
    "border": "#F2D8DF",
    "accent": "#D96B8A",
    "accent_soft": "#E695AC",
    "track": "#F7E3E8",
    "text": "#3B3336",
    "muted": "#786B6F",
}

GRAPHQL_QUERY = """
query($login: String!) {
  user(login: $login) {
    pinnedItems(first: 6, types: REPOSITORY) {
      nodes {
        ... on Repository {
          name
          nameWithOwner
          description
          url
          isPrivate
          stargazerCount
          forkCount
          primaryLanguage { name color }
        }
      }
    }
    contributionsCollection {
      totalCommitContributions
      totalPullRequestContributions
      totalIssueContributions
      totalRepositoriesWithContributedCommits
      restrictedContributionsCount
    }
    repositories(first: 100, ownerAffiliations: OWNER, isFork: false, privacy: PUBLIC, orderBy: {field: STARGAZERS, direction: DESC}) {
      nodes {
        name
        nameWithOwner
        description
        url
        stargazerCount
        forkCount
        primaryLanguage { name color }
        languages(first: 6, orderBy: {field: SIZE, direction: DESC}) {
          edges {
            size
            node { name color }
          }
        }
      }
    }
  }
}
"""


def fetch_graphql(token: str) -> dict:
    payload = json.dumps({"query": GRAPHQL_QUERY, "variables": {"login": USERNAME}}).encode("utf-8")
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=payload,
        headers={
            "Authorization": f"bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": f"{USERNAME}-profile-bot",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    if "errors" in data:
        raise RuntimeError(f"GraphQL error: {data['errors']}")
    return data["data"]["user"]


def compute_rank(stars: int, commits: int, prs: int, issues: int) -> tuple[str, float]:
    score = stars * 3 + commits * 0.12 + prs * 4 + issues * 1.5
    if score >= 220:
        return "A+", 0.88
    if score >= 140:
        return "A", 0.80
    if score >= 80:
        return "A-", 0.72
    if score >= 40:
        return "B+", 0.64
    return "B", 0.55


def fmt_num(n: int) -> str:
    if n >= 1000:
        return f"{n / 1000:.1f}k"
    return str(n)


def escape(s: str) -> str:
    return html.escape(s or "", quote=True)


def truncate_text(text: str, max_units: int = 74) -> str:
    """Truncate text by visual width (CJK counts as 2, ASCII as 1)."""
    if not text:
        return ""
    units = 0
    out: list[str] = []
    for ch in text.strip():
        w = 2 if ord(ch) > 127 else 1
        if units + w > max_units:
            return "".join(out).rstrip() + "..."
        out.append(ch)
        units += w
    return "".join(out)


def render_stats_svg(stats: dict) -> str:
    c = PALETTE
    commits = stats["commits"]
    stars = stats["stars"]
    prs = stats["prs"]
    issues = stats["issues"]
    contributed = stats["contributed"]
    grade, progress = compute_rank(stars, commits, prs, issues)

    radius = 34
    circumference = 2 * 3.1415926 * radius
    dash_offset = circumference * (1 - progress)

    rows = [
        ("Total Stars Earned:", fmt_num(stars), "M12 17.27L18.18 21l-1.64-7.03L22 9.24l-7.19-.61L12 2 9.19 8.63 2 9.24l5.46 4.73L5.82 21z"),
        ("Total Commits (1y):", fmt_num(commits), "M12 2a10 10 0 1 0 10 10A10 10 0 0 0 12 2zm1 11h-4V7h2v4h2z"),
        ("Total PRs:", fmt_num(prs), "M6 3a3 3 0 0 0-1 5.83v6.34A3.001 3.001 0 1 0 7 15.17V8.83A3.001 3.001 0 0 0 6 3zm12 12.17V9a3 3 0 0 0-3-3h-2V4l-3 3 3 3V8h2a1 1 0 0 1 1 1v6.17a3 3 0 1 0 2 0z"),
        ("Total Issues:", fmt_num(issues), "M12 2a10 10 0 1 0 10 10A10 10 0 0 0 12 2zm1 15h-2v-2h2zm0-4h-2V7h2z"),
        ("Contributed to (1y):", fmt_num(contributed), "M4 4h16v12H5.17L4 17.17V4zm0-2a2 2 0 0 0-2 2v16l4-4h14a2 2 0 0 0 2-2V4a2 2 0 0 0-2-2z"),
    ]

    row_svg = []
    for i, (label, val, icon_path) in enumerate(rows):
        y = 66 + i * 24
        row_svg.append(
            f'<g transform="translate(24, {y})">'
            f'<svg x="0" y="-12" width="15" height="15" viewBox="0 0 24 24" fill="{c["accent_soft"]}">'
            f'<path d="{icon_path}"/></svg>'
            f'<text x="24" y="0" class="label">{escape(label)}</text>'
            f'<text x="225" y="0" class="value">{escape(val)}</text>'
            f'</g>'
        )

    return f'''<svg width="460" height="195" viewBox="0 0 460 195" fill="none" xmlns="http://www.w3.org/2000/svg">
  <style>
    .title {{ font: 600 16px "Segoe UI", -apple-system, BlinkMacSystemFont, Ubuntu, sans-serif; fill: {c["accent"]}; }}
    .label {{ font: 500 13px "Segoe UI", -apple-system, BlinkMacSystemFont, Ubuntu, sans-serif; fill: {c["text"]}; }}
    .value {{ font: 700 13px "Segoe UI", -apple-system, BlinkMacSystemFont, Ubuntu, sans-serif; fill: {c["text"]}; }}
    .grade {{ font: 700 22px "Segoe UI", -apple-system, BlinkMacSystemFont, Ubuntu, sans-serif; fill: {c["accent"]}; }}
  </style>
  <rect x="0.5" y="0.5" width="459" height="194" rx="8" fill="{c["bg"]}" stroke="{c["border"]}"/>
  <text x="24" y="34" class="title">GitHub Stats</text>
  {"".join(row_svg)}
  <g transform="translate(374, 108)">
    <circle cx="0" cy="0" r="{radius}" stroke="{c["track"]}" stroke-width="6" fill="none"/>
    <circle cx="0" cy="0" r="{radius}" stroke="{c["accent"]}" stroke-width="6" fill="none"
      stroke-linecap="round" stroke-dasharray="{circumference:.2f}" stroke-dashoffset="{dash_offset:.2f}"
      transform="rotate(-90)"/>
    <text x="0" y="7" text-anchor="middle" class="grade">{escape(grade)}</text>
  </g>
</svg>'''


def render_languages_svg(langs: list[dict]) -> str:
    c = PALETTE
    total = sum(x["size"] for x in langs) or 1
    top_langs = langs[:8]

    bar_x = 24
    bar_w = 372
    bar_segments = []
    cur_x = float(bar_x)
    for item in top_langs:
        w = (item["size"] / total) * bar_w
        if w < 1.5:
            continue
        color = item["color"] or c["accent_soft"]
        bar_segments.append(
            f'<rect x="{cur_x:.2f}" y="52" width="{w:.2f}" height="8" fill="{escape(color)}"/>'
        )
        cur_x += w

    items_svg = []
    for idx, item in enumerate(top_langs):
        col = idx // 4
        row = idx % 4
        x = 24 + col * 192
        y = 88 + row * 24
        pct = (item["size"] / total) * 100
        color = item["color"] or c["accent_soft"]
        items_svg.append(
            f'<g transform="translate({x}, {y})">'
            f'<circle cx="5" cy="-4" r="4.5" fill="{escape(color)}"/>'
            f'<text x="16" y="0" class="lang">{escape(item["name"])} {pct:.2f}%</text>'
            f'</g>'
        )

    return f'''<svg width="420" height="195" viewBox="0 0 420 195" fill="none" xmlns="http://www.w3.org/2000/svg">
  <defs>
    <clipPath id="lang-bar-clip">
      <rect x="{bar_x}" y="52" width="{bar_w}" height="8" rx="4"/>
    </clipPath>
  </defs>
  <style>
    .title {{ font: 600 16px "Segoe UI", -apple-system, BlinkMacSystemFont, Ubuntu, sans-serif; fill: {c["accent"]}; }}
    .lang {{ font: 500 12.5px "Segoe UI", -apple-system, BlinkMacSystemFont, Ubuntu, sans-serif; fill: {c["text"]}; }}
  </style>
  <rect x="0.5" y="0.5" width="419" height="194" rx="8" fill="{c["bg"]}" stroke="{c["border"]}"/>
  <text x="24" y="34" class="title">Most Used Languages</text>
  <rect x="{bar_x}" y="52" width="{bar_w}" height="8" rx="4" fill="{c["track"]}"/>
  <g clip-path="url(#lang-bar-clip)">
    {"".join(bar_segments)}
  </g>
  {"".join(items_svg)}
</svg>'''


def render_projects_svg(repos: list[dict]) -> str:
    c = PALETTE
    card_h = 92
    gap = 12
    total_h = len(repos) * card_h + max(0, len(repos) - 1) * gap
    width = 892

    cards = []
    for idx, repo in enumerate(repos):
        y = idx * (card_h + gap)
        lang = repo.get("primaryLanguage") or {}
        lang_name = lang.get("name") or "Other"
        lang_color = lang.get("color") or c["accent_soft"]
        desc = truncate_text(repo.get("description") or "No description provided.", 92)
        stars = fmt_num(repo.get("stargazerCount", 0))
        forks = fmt_num(repo.get("forkCount", 0))

        cards.append(
            f'<g transform="translate(0, {y})">'
            f'<rect x="0.5" y="0.5" width="{width - 1}" height="{card_h - 1}" rx="8" fill="{c["card_bg"]}" stroke="{c["border"]}"/>'
            f'<svg x="20" y="17" width="16" height="16" viewBox="0 0 16 16" fill="{c["accent_soft"]}">'
            f'<path fill-rule="evenodd" d="M2 2.5A2.5 2.5 0 014.5 0h8.75a.75.75 0 01.75.75v12.5a.75.75 0 01-.75.75h-2.5a.75.75 0 110-1.5h1.75v-2h-8a1 1 0 00-.714 1.7.75.75 0 01-1.072 1.05A2.495 2.495 0 012 11.5v-9zm10.5-1V9h-8c-.356 0-.694.074-1 .208V2.5a1 1 0 011-1h8z"/></svg>'
            f'<text x="44" y="30" class="repo-name">{escape(repo["nameWithOwner"])}</text>'
            f'<text x="20" y="53" class="repo-desc">{escape(desc)}</text>'
            f'<circle cx="25" cy="72" r="4.5" fill="{escape(lang_color)}"/>'
            f'<text x="36" y="76" class="meta">{escape(lang_name)}</text>'
            f'<svg x="130" y="65" width="13" height="13" viewBox="0 0 16 16" fill="{c["muted"]}">'
            f'<path fill-rule="evenodd" d="M8 .25a.75.75 0 01.673.418l1.882 3.815 4.21.612a.75.75 0 01.416 1.279l-3.046 2.97.719 4.192a.75.75 0 01-1.088.791L8 12.347l-3.766 1.98a.75.75 0 01-1.088-.79l.72-4.194L.818 6.374a.75.75 0 01.416-1.28l4.21-.611L7.327.668A.75.75 0 018 .25z"/></svg>'
            f'<text x="148" y="76" class="meta">{escape(stars)}</text>'
            f'<svg x="198" y="65" width="13" height="13" viewBox="0 0 16 16" fill="{c["muted"]}">'
            f'<path fill-rule="evenodd" d="M5 3.25a.75.75 0 11-1.5 0 .75.75 0 011.5 0zm0 2.122a2.25 2.25 0 10-1.5 0v.878A2.25 2.25 0 005.75 8.5h1.5v2.128a2.251 2.251 0 101.5 0V8.5h1.5a2.25 2.25 0 002.25-2.25v-.878a2.25 2.25 0 10-1.5 0v.878a.75.75 0 01-.75.75h-4.5A.75.75 0 015 6.25v-.878zm3.75 7.378a.75.75 0 11-1.5 0 .75.75 0 011.5 0zm3-8.75a.75.75 0 100-1.5.75.75 0 000 1.5z"/></svg>'
            f'<text x="215" y="76" class="meta">{escape(forks)}</text>'
            f'</g>'
        )

    return f'''<svg width="{width}" height="{total_h}" viewBox="0 0 {width} {total_h}" fill="none" xmlns="http://www.w3.org/2000/svg">
  <style>
    .repo-name {{ font: 600 15px "Segoe UI", -apple-system, BlinkMacSystemFont, Ubuntu, sans-serif; fill: {c["accent"]}; }}
    .repo-desc {{ font: 400 12.5px "Segoe UI", -apple-system, BlinkMacSystemFont, Ubuntu, sans-serif; fill: {c["text"]}; }}
    .meta {{ font: 500 12px "Segoe UI", -apple-system, BlinkMacSystemFont, Ubuntu, sans-serif; fill: {c["muted"]}; }}
  </style>
  {"".join(cards)}
</svg>'''


def fetch_blog_posts(limit: int = 5) -> list[tuple[str, str, str]]:
    try:
        req = urllib.request.Request(
            BLOG_SEARCH_URL,
            headers={"User-Agent": f"{USERNAME}-profile-bot"},
        )
        with urllib.request.urlopen(req, timeout=20) as resp:
            xml_bytes = resp.read()
        root = ET.fromstring(xml_bytes)
    except (urllib.error.URLError, ET.ParseError, TimeoutError) as exc:
        print(f"Warn: failed to fetch blog posts: {exc}", file=sys.stderr)
        return []

    posts: list[tuple[str, str, str]] = []
    for entry in root.findall("entry"):
        title = (entry.findtext("title") or "").strip()
        raw_url = (entry.findtext("url") or "").strip()
        if not title or not raw_url:
            continue
        m = re.search(r"/(\d{4})/(\d{2})/(\d{2})/", raw_url)
        date_str = f"{m.group(1)}-{m.group(2)}-{m.group(3)}" if m else "0000-00-00"
        full_url = raw_url if raw_url.startswith("http") else f"{BLOG_BASE_URL}{raw_url}"
        posts.append((date_str, title, full_url))

    posts.sort(key=lambda x: x[0], reverse=True)
    return posts[:limit]


def update_readme_posts(posts: list[tuple[str, str, str]]) -> None:
    if not posts or not README_PATH.exists():
        return
    content = README_PATH.read_text(encoding="utf-8")
    start_marker = "<!-- BLOG-POST-LIST:START -->"
    end_marker = "<!-- BLOG-POST-LIST:END -->"
    if start_marker not in content or end_marker not in content:
        return
    lines = [
        f"- `{date_str}` — [{title}]({url})"
        for date_str, title, url in posts
    ]
    replacement = f"{start_marker}\n" + "\n".join(lines) + f"\n{end_marker}"
    new_content = re.sub(
        rf"{re.escape(start_marker)}.*?{re.escape(end_marker)}",
        replacement,
        content,
        flags=re.DOTALL,
    )
    if new_content != content:
        README_PATH.write_text(new_content, encoding="utf-8")


def main() -> int:
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if not token:
        print("Error: GITHUB_TOKEN or GH_TOKEN environment variable is required.", file=sys.stderr)
        return 1

    user = fetch_graphql(token)
    contrib = user["contributionsCollection"]
    repos = user["repositories"]["nodes"]

    total_stars = sum(r.get("stargazerCount", 0) for r in repos)
    total_commits = contrib.get("totalCommitContributions", 0) + contrib.get("restrictedContributionsCount", 0)

    lang_totals: dict[str, dict] = {}
    for repo in repos:
        for edge in repo.get("languages", {}).get("edges", []):
            name = edge["node"]["name"]
            color = edge["node"].get("color")
            size = edge["size"]
            if name not in lang_totals:
                lang_totals[name] = {"name": name, "color": color, "size": 0}
            lang_totals[name]["size"] += size

    sorted_langs = sorted(lang_totals.values(), key=lambda x: x["size"], reverse=True)

    pinned = [
        r for r in user["pinnedItems"]["nodes"]
        if r and not r.get("isPrivate") and r.get("description")
    ]
    if len(pinned) < 4:
        existing = {r["name"] for r in pinned}
        for r in repos:
            if r["name"] not in existing and r.get("description"):
                pinned.append(r)
                existing.add(r["name"])
            if len(pinned) >= 4:
                break
    featured_repos = pinned[:4]

    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    (ASSETS_DIR / "stats.svg").write_text(
        render_stats_svg(
            {
                "stars": total_stars,
                "commits": total_commits,
                "prs": contrib.get("totalPullRequestContributions", 0),
                "issues": contrib.get("totalIssueContributions", 0),
                "contributed": contrib.get("totalRepositoriesWithContributedCommits", 0),
            }
        ),
        encoding="utf-8",
    )
    (ASSETS_DIR / "languages.svg").write_text(render_languages_svg(sorted_langs), encoding="utf-8")
    (ASSETS_DIR / "projects.svg").write_text(render_projects_svg(featured_repos), encoding="utf-8")

    posts = fetch_blog_posts(5)
    update_readme_posts(posts)
    print(f"Generated cards for {USERNAME}: {len(featured_repos)} projects, {len(posts)} blog posts.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
