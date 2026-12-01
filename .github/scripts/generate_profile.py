#!/usr/bin/env python3
"""Generate dark & light warm-paper rose-pink SVG profile cards."""

from __future__ import annotations

import html
import json
import os
import re
import sys
import urllib.request
from pathlib import Path

USERNAME = os.environ.get("GH_USERNAME", "HMuSeaB")
ROOT = Path(__file__).resolve().parents[2]
ASSETS_DIR = ROOT / "assets"
README_PATH = ROOT / "README.md"

THEMES = {
    "light": {
        "bg": "#FFF9FB",
        "border": "#F6DCE4",
        "title": "#D86C8E",
        "icon": "#EC8CA9",
        "ring": "#F09BB5",
        "track": "#F7E3E8",
        "text": "#4A4246",
        "muted": "#7D7076",
    },
    "dark": {
        "bg": "#161316",
        "border": "#36272E",
        "title": "#F4A8C0",
        "icon": "#F4A8C0",
        "ring": "#F4A8C0",
        "track": "#2D2026",
        "text": "#E6DCE0",
        "muted": "#9E8E95",
    },
}

GRAPHQL_QUERY = """
query($login: String!) {
  user(login: $login) {
    followers {
      totalCount
    }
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
      totalPullRequestReviewContributions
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


def _exponential_cdf(x: float) -> float:
    return 1.0 - (2.0 ** (-x))


def _log_normal_cdf(x: float) -> float:
    return x / (1.0 + x)


def compute_rank(
    stars: int,
    commits: int,
    prs: int,
    issues: int,
    reviews: int = 0,
    followers: int = 0,
) -> tuple[str, float]:
    """Official github-readme-stats calculateRank formula."""
    commits_median, commits_weight = 250.0, 2.0
    prs_median, prs_weight = 50.0, 3.0
    issues_median, issues_weight = 25.0, 1.0
    reviews_median, reviews_weight = 2.0, 1.0
    stars_median, stars_weight = 50.0, 4.0
    followers_median, followers_weight = 10.0, 1.0

    total_weight = (
        commits_weight
        + prs_weight
        + issues_weight
        + reviews_weight
        + stars_weight
        + followers_weight
    )

    rank = 1.0 - (
        commits_weight * _exponential_cdf(commits / commits_median)
        + prs_weight * _exponential_cdf(prs / prs_median)
        + issues_weight * _exponential_cdf(issues / issues_median)
        + reviews_weight * _exponential_cdf(reviews / reviews_median)
        + stars_weight * _log_normal_cdf(stars / stars_median)
        + followers_weight * _log_normal_cdf(followers / followers_median)
    ) / total_weight

    percentile = rank * 100.0
    thresholds = [1.0, 12.5, 25.0, 37.5, 50.0, 62.5, 75.0, 87.5, 100.0]
    levels = ["S", "A+", "A", "A-", "B+", "B", "B-", "C+", "C"]
    level = "C"
    for thresh, lvl in zip(thresholds, levels):
        if percentile <= thresh:
            level = lvl
            break

    progress = max(0.05, min(0.98, 1.0 - rank))
    return level, progress


def fmt_num(n: int) -> str:
    if n >= 1000:
        return f"{n / 1000:.1f}k"
    return str(n)


def escape(s: str) -> str:
    return html.escape(s or "", quote=True)


def truncate_text(text: str, max_units: int = 86) -> str:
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


def render_stats_svg(stats: dict, theme_name: str) -> str:
    c = THEMES[theme_name]
    grade, progress = compute_rank(
        stats["stars"],
        stats["commits"],
        stats["prs"],
        stats["issues"],
        stats.get("reviews", 0),
        stats.get("followers", 0),
    )

    radius = 32
    circumference = 2 * 3.1415926 * radius
    dash_offset = circumference * (1 - progress)

    rows = [
        ("Total Stars Earned:", fmt_num(stats["stars"]), "M8 .25a.75.75 0 01.673.418l1.882 3.815 4.21.612a.75.75 0 01.416 1.279l-3.046 2.97.719 4.192a.75.75 0 01-1.088.791L8 12.347l-3.766 1.98a.75.75 0 01-1.088-.79l.72-4.194L.818 6.374a.75.75 0 01.416-1.28l4.21-.611L7.327.668A.75.75 0 018 .25z"),
        ("Total Commits (1y):", fmt_num(stats["commits"]), "M8 3.5a.5.5 0 00-1 0V9a.5.5 0 00.252.434l3.5 2a.5.5 0 00.496-.868L8 8.71V3.5zM8 16A8 8 0 108 0a8 8 0 000 16zm7-8A7 7 0 111 8a7 7 0 0114 0z"),
        ("Total PRs:", fmt_num(stats["prs"]), "M7.177 3.073L9.573.677A.25.25 0 0110 .854v4.792a.25.25 0 01-.427.177L7.177 3.427a.25.25 0 010-.354zM3.75 2.5a.75.75 0 100 1.5.75.75 0 000-1.5zm-2.25.75a2.25 2.25 0 113 2.122v5.256a2.251 2.251 0 11-1.5 0V5.372A2.25 2.25 0 011.5 3.25zM11 2.5h-1V4h1a1 1 0 011 1v5.628a2.251 2.251 0 101.5 0V5A2.5 2.5 0 0011 2.5zm1 10.25a.75.75 0 111.5 0 .75.75 0 01-1.5 0zM3.75 12a.75.75 0 100 1.5.75.75 0 000-1.5z"),
        ("Total Issues:", fmt_num(stats["issues"]), "M8 1.5a6.5 6.5 0 100 13 6.5 6.5 0 000-13zM0 8a8 8 0 1116 0A8 8 0 010 8zm9 3a1 1 0 11-2 0 1 1 0 012 0zm-.25-6.25a.75.75 0 00-1.5 0v3.5a.75.75 0 001.5 0v-3.5z"),
        ("Contributed to (1y):", fmt_num(stats["contributed"]), "M2 2.5A2.5 2.5 0 014.5 0h8.75a.75.75 0 01.75.75v12.5a.75.75 0 01-.75.75h-2.5a.75.75 0 110-1.5h1.75v-2h-8a1 1 0 00-.714 1.7.75.75 0 01-1.072 1.05A2.495 2.495 0 012 11.5v-9zm10.5-1V9h-8c-.356 0-.694.074-1 .208V2.5a1 1 0 011-1h8z"),
    ]

    row_svg = []
    for i, (label, val, icon_path) in enumerate(rows):
        y = 58 + i * 22
        row_svg.append(
            f'<g transform="translate(22, {y})">'
            f'<svg x="0" y="-11" width="14" height="14" viewBox="0 0 16 16" fill="{c["icon"]}">'
            f'<path fill-rule="evenodd" d="{icon_path}"/></svg>'
            f'<text x="22" y="0" class="label">{escape(label)}</text>'
            f'<text x="210" y="0" class="value">{escape(val)}</text>'
            f'</g>'
        )

    return f'''<svg width="420" height="172" viewBox="0 0 420 172" fill="none" xmlns="http://www.w3.org/2000/svg">
  <style>
    .title {{ font: 600 15.5px "Segoe UI", -apple-system, BlinkMacSystemFont, Ubuntu, sans-serif; fill: {c["title"]}; }}
    .label {{ font: 500 12.5px "Segoe UI", -apple-system, BlinkMacSystemFont, Ubuntu, sans-serif; fill: {c["text"]}; }}
    .value {{ font: 700 12.5px "Segoe UI", -apple-system, BlinkMacSystemFont, Ubuntu, sans-serif; fill: {c["text"]}; }}
    .grade {{ font: 700 20px "Segoe UI", -apple-system, BlinkMacSystemFont, Ubuntu, sans-serif; fill: {c["title"]}; }}
  </style>
  <rect x="0.5" y="0.5" width="419" height="171" rx="12" fill="{c["bg"]}" stroke="{c["border"]}"/>
  <text x="22" y="31" class="title">GitHub Stats</text>
  {"".join(row_svg)}
  <g transform="translate(342, 95)">
    <circle cx="0" cy="0" r="{radius}" stroke="{c["track"]}" stroke-width="5.5" fill="none"/>
    <circle cx="0" cy="0" r="{radius}" stroke="{c["ring"]}" stroke-width="5.5" fill="none"
      stroke-linecap="round" stroke-dasharray="{circumference:.2f}" stroke-dashoffset="{dash_offset:.2f}"
      transform="rotate(-90)"/>
    <text x="0" y="7" text-anchor="middle" class="grade">{escape(grade)}</text>
  </g>
</svg>'''


def render_languages_svg(langs: list[dict], theme_name: str) -> str:
    c = THEMES[theme_name]
    total = sum(x["size"] for x in langs) or 1
    top_langs = langs[:8]

    bar_x = 22
    bar_w = 326
    bar_segments = []
    cur_x = float(bar_x)
    for item in top_langs:
        w = (item["size"] / total) * bar_w
        if w < 1.5:
            continue
        color = item["color"] or c["icon"]
        bar_segments.append(
            f'<rect x="{cur_x:.2f}" y="47" width="{w:.2f}" height="8" fill="{escape(color)}"/>'
        )
        cur_x += w

    items_svg = []
    for idx, item in enumerate(top_langs):
        col = idx // 4
        row = idx % 4
        x = 22 + col * 168
        y = 79 + row * 22
        pct = (item["size"] / total) * 100
        color = item["color"] or c["icon"]
        items_svg.append(
            f'<g transform="translate({x}, {y})">'
            f'<circle cx="4.5" cy="-4" r="4" fill="{escape(color)}"/>'
            f'<text x="14" y="0" class="lang">{escape(item["name"])} {pct:.2f}%</text>'
            f'</g>'
        )

    return f'''<svg width="370" height="172" viewBox="0 0 370 172" fill="none" xmlns="http://www.w3.org/2000/svg">
  <defs>
    <clipPath id="lang-bar-clip">
      <rect x="{bar_x}" y="47" width="{bar_w}" height="8" rx="4"/>
    </clipPath>
  </defs>
  <style>
    .title {{ font: 600 15.5px "Segoe UI", -apple-system, BlinkMacSystemFont, Ubuntu, sans-serif; fill: {c["title"]}; }}
    .lang {{ font: 500 12px "Segoe UI", -apple-system, BlinkMacSystemFont, Ubuntu, sans-serif; fill: {c["text"]}; }}
  </style>
  <rect x="0.5" y="0.5" width="369" height="171" rx="12" fill="{c["bg"]}" stroke="{c["border"]}"/>
  <text x="22" y="31" class="title">Most Used Languages</text>
  <rect x="{bar_x}" y="47" width="{bar_w}" height="8" rx="4" fill="{c["track"]}"/>
  <g clip-path="url(#lang-bar-clip)">
    {"".join(bar_segments)}
  </g>
  {"".join(items_svg)}
</svg>'''


def render_single_project_svg(repo: dict, theme_name: str) -> str:
    c = THEMES[theme_name]
    width = 800
    height = 96
    lang = repo.get("primaryLanguage") or {}
    lang_name = lang.get("name") or "Other"
    lang_color = lang.get("color") or c["icon"]
    desc = truncate_text(repo.get("description") or "No description provided.", 94)
    stars = fmt_num(repo.get("stargazerCount", 0))
    forks = fmt_num(repo.get("forkCount", 0))

    return f'''<svg width="{width}" height="{height}" viewBox="0 0 {width} {height}" fill="none" xmlns="http://www.w3.org/2000/svg">
  <style>
    .repo-name {{ font: 600 15px "Segoe UI", -apple-system, BlinkMacSystemFont, Ubuntu, sans-serif; fill: {c["title"]}; }}
    .repo-desc {{ font: 400 12.5px "Segoe UI", -apple-system, BlinkMacSystemFont, Ubuntu, sans-serif; fill: {c["text"]}; }}
    .meta {{ font: 500 12px "Segoe UI", -apple-system, BlinkMacSystemFont, Ubuntu, sans-serif; fill: {c["muted"]}; }}
  </style>
  <rect x="0.5" y="0.5" width="{width - 1}" height="{height - 1}" rx="12" fill="{c["bg"]}" stroke="{c["border"]}"/>
  <svg x="20" y="18" width="16" height="16" viewBox="0 0 16 16" fill="{c["icon"]}">
    <path fill-rule="evenodd" d="M2 2.5A2.5 2.5 0 014.5 0h8.75a.75.75 0 01.75.75v12.5a.75.75 0 01-.75.75h-2.5a.75.75 0 110-1.5h1.75v-2h-8a1 1 0 00-.714 1.7.75.75 0 01-1.072 1.05A2.495 2.495 0 012 11.5v-9zm10.5-1V9h-8c-.356 0-.694.074-1 .208V2.5a1 1 0 011-1h8z"/>
  </svg>
  <text x="44" y="31" class="repo-name">{escape(repo["nameWithOwner"])}</text>
  <text x="20" y="55" class="repo-desc">{escape(desc)}</text>
  <circle cx="25" cy="75" r="4.5" fill="{escape(lang_color)}"/>
  <text x="36" y="79" class="meta">{escape(lang_name)}</text>
  <svg x="125" y="68" width="13" height="13" viewBox="0 0 16 16" fill="{c["muted"]}">
    <path fill-rule="evenodd" d="M8 .25a.75.75 0 01.673.418l1.882 3.815 4.21.612a.75.75 0 01.416 1.279l-3.046 2.97.719 4.192a.75.75 0 01-1.088.791L8 12.347l-3.766 1.98a.75.75 0 01-1.088-.79l.72-4.194L.818 6.374a.75.75 0 01.416-1.28l4.21-.611L7.327.668A.75.75 0 018 .25z"/>
  </svg>
  <text x="143" y="79" class="meta">{escape(stars)}</text>
  <svg x="190" y="68" width="13" height="13" viewBox="0 0 16 16" fill="{c["muted"]}">
    <path fill-rule="evenodd" d="M5 3.25a.75.75 0 11-1.5 0 .75.75 0 011.5 0zm0 2.122a2.25 2.25 0 10-1.5 0v.878A2.25 2.25 0 005.75 8.5h1.5v2.128a2.251 2.251 0 101.5 0V8.5h1.5a2.25 2.25 0 002.25-2.25v-.878a2.25 2.25 0 10-1.5 0v.878a.75.75 0 01-.75.75h-4.5A.75.75 0 015 6.25v-.878zm3.75 7.378a.75.75 0 11-1.5 0 .75.75 0 011.5 0zm3-8.75a.75.75 0 100-1.5.75.75 0 000 1.5z"/>
  </svg>
  <text x="207" y="79" class="meta">{escape(forks)}</text>
</svg>'''


def update_readme_projects(repos: list[dict]) -> None:
    if not README_PATH.exists():
        return
    content = README_PATH.read_text(encoding="utf-8")
    start_marker = "<!-- PROJECTS:START -->"
    end_marker = "<!-- PROJECTS:END -->"
    if start_marker not in content or end_marker not in content:
        return
    blocks = []
    for idx, repo in enumerate(repos, start=1):
        url = repo["url"]
        name = escape(repo["nameWithOwner"])
        blocks.append(
            f'<p align="left">\n'
            f'  <a href="{url}">'
            f'<picture>'
            f'<source media="(prefers-color-scheme: dark)" srcset="./assets/project-{idx}-dark.svg" />'
            f'<source media="(prefers-color-scheme: light)" srcset="./assets/project-{idx}-light.svg" />'
            f'<img align="center" alt="{name}" src="./assets/project-{idx}-light.svg" />'
            f'</picture></a>\n'
            f'</p>'
        )
    replacement = f"{start_marker}\n" + "\n".join(blocks) + f"\n{end_marker}"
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
    stats_payload = {
        "stars": total_stars,
        "commits": total_commits,
        "prs": contrib.get("totalPullRequestContributions", 0),
        "issues": contrib.get("totalIssueContributions", 0),
        "reviews": contrib.get("totalPullRequestReviewContributions", 0),
        "followers": user.get("followers", {}).get("totalCount", 0),
        "contributed": contrib.get("totalRepositoriesWithContributedCommits", 0),
    }

    for theme_name in ("light", "dark"):
        (ASSETS_DIR / f"stats-{theme_name}.svg").write_text(
            render_stats_svg(stats_payload, theme_name), encoding="utf-8"
        )
        (ASSETS_DIR / f"languages-{theme_name}.svg").write_text(
            render_languages_svg(sorted_langs, theme_name), encoding="utf-8"
        )
        for idx, repo in enumerate(featured_repos, start=1):
            (ASSETS_DIR / f"project-{idx}-{theme_name}.svg").write_text(
                render_single_project_svg(repo, theme_name), encoding="utf-8"
            )

    update_readme_projects(featured_repos)
    print(f"Generated dark & light cards for {USERNAME}: {len(featured_repos)} projects.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
