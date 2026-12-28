#!/usr/bin/env python3
"""Generate crisp, dual-theme (dark/light) bespoke SVG assets for MurasoliB's GitHub profile README.

Zero external Python dependencies — uses only the standard library so it runs effortlessly
in GitHub Actions and locally.

Usage:
  # From a saved GraphQL JSON response:
  python scripts/generate_profile.py --input github_data.json --output-dir assets

  # Live via GitHub GraphQL API (in GitHub Actions):
  GITHUB_TOKEN=... python scripts/generate_profile.py --user MurasoliB --output-dir assets
"""

from __future__ import annotations

import argparse
import html
import json
import math
import os
import sys
import urllib.error
import urllib.request
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

# ---------------------------------------------------------------------------
# Design tokens — Obsidian Bento × Editorial Terminal (Portfolio-Matched)
# ---------------------------------------------------------------------------

SANS = "'Segoe UI', -apple-system, BlinkMacSystemFont, 'Helvetica Neue', Arial, sans-serif"
MONO = "'SFMono-Regular', Consolas, 'Liberation Mono', Menlo, monospace"

THEMES: dict[str, dict[str, str]] = {
    "dark": {
        "bg": "#0b0e14",
        "card": "#111622",
        "card_alt": "#0e131d",
        "pill_bg": "#182030",
        "pill_border": "#263147",
        "border": "#222938",
        "border_strong": "#334155",
        "text": "#f8fafc",
        "text_sec": "#94a3b8",
        "text_muted": "#64748b",
        "accent": "#ff2e97",
        "accent_2": "#a855f7",
        "accent_3": "#38bdf8",
        "accent_soft": "#ff2e971f",
        "accent_text": "#ff79bc",
        "green": "#22c55e",
        "green_soft": "#22c55e1f",
        "green_text": "#4ade80",
        "gold": "#fbbf24",
        "dot": "#263147",
        "grid_line": "#1a2232",
        "bar_track": "#1e2636",
        "spark_bar": "#263147",
        "spark_bar_hi": "#ff2e97",
        "glow_opacity": "0.24",
        "glow2_opacity": "0.18",
        "win_close": "#ff5f57",
        "win_min": "#febc2e",
        "win_max": "#28c840",
        "code_key": "#7dd3fc",
        "code_str": "#f9a8d4",
        "code_num": "#c4b5fd",
        "code_punc": "#64748b",
    },
    "light": {
        "bg": "#ffffff",
        "card": "#f8fafc",
        "card_alt": "#f1f5f9",
        "pill_bg": "#f1f5f9",
        "pill_border": "#e2e8f0",
        "border": "#e2e8f0",
        "border_strong": "#cbd5e1",
        "text": "#0f172a",
        "text_sec": "#475569",
        "text_muted": "#64748b",
        "accent": "#db2777",
        "accent_2": "#7c3aed",
        "accent_3": "#0284c7",
        "accent_soft": "#db277714",
        "accent_text": "#be185d",
        "green": "#16a34a",
        "green_soft": "#16a34a16",
        "green_text": "#15803d",
        "gold": "#d97706",
        "dot": "#cbd5e1",
        "grid_line": "#f1f5f9",
        "bar_track": "#e2e8f0",
        "spark_bar": "#cbd5e1",
        "spark_bar_hi": "#db2777",
        "glow_opacity": "0.13",
        "glow2_opacity": "0.10",
        "win_close": "#ff5f57",
        "win_min": "#febc2e",
        "win_max": "#28c840",
        "code_key": "#0369a1",
        "code_str": "#be185d",
        "code_num": "#6d28d9",
        "code_punc": "#94a3b8",
    },
}

# Featured flagship projects (public repos only)
FEATURED_PROJECTS: list[dict[str, Any]] = [
    {
        "slug": "cadence",
        "repo": "cadence-timetable",
        "title": "Cadence Timetable",
        "tag": "LIVE",
        "tag_kind": "live",
        "line1": "Constraint-based college timetable engine using",
        "line2": "Google OR-Tools CP-SAT, FastAPI & CSV/Excel import.",
        "pills": ["OR-Tools", "FastAPI", "Python"],
        "lang": "Python",
        "lang_color": "#3572A5",
        "icon": "calendar",
    },
    {
        "slug": "ultron",
        "repo": "Ultron-The-AI-Assistant",
        "title": "ULTRON AI",
        "tag": "AI",
        "tag_kind": "stars",
        "line1": "Personal voice & desktop assistant in Python with",
        "line2": "context-aware memory and Windows app automation.",
        "pills": ["Voice AI", "Automation", "Python"],
        "lang": "Python",
        "lang_color": "#3572A5",
        "icon": "cpu",
    },
    {
        "slug": "flood",
        "repo": "Flood-Simulation-GIS",
        "title": "GIS Flood Simulation",
        "tag": "GIS",
        "tag_kind": "label",
        "line1": "Geospatial DEM processing, dam-break modeling",
        "line2": "and interactive flood-depth inundation maps.",
        "pills": ["DEM", "Hydrology", "GIS"],
        "lang": "Python",
        "lang_color": "#3572A5",
        "icon": "waves",
    },
    {
        "slug": "nlq",
        "repo": "Student-Details-Search-Using-Natural-Language-Query",
        "title": "NL Student Search",
        "tag": "NLP",
        "tag_kind": "stars",
        "line1": "Natural-language academic query platform powered",
        "line2": "by Groq LPU inference for instant record filtering.",
        "pills": ["Svelte", "Groq API", "JavaScript"],
        "lang": "Svelte",
        "lang_color": "#ff3e00",
        "icon": "search",
    },
    {
        "slug": "oralvision",
        "repo": "Oral-Cancer-Prediction-Using-Artificial-Intelligence",
        "title": "OralVision AI",
        "tag": "CV",
        "tag_kind": "label",
        "line1": "Deep learning computer vision system for early",
        "line2": "oral lesion classification & risk assessment.",
        "pills": ["CNN", "Deep Learning", "Python"],
        "lang": "Python",
        "lang_color": "#3572A5",
        "icon": "eye",
    },
    {
        "slug": "clubs",
        "repo": "Centralised-Clubs-Cells",
        "title": "Centralised Clubs & Cells",
        "tag": "FULL-STACK",
        "tag_kind": "label",
        "line1": "Campus club & cell platform featuring multi-tier",
        "line2": "approvals, activity logs and slot scheduling.",
        "pills": ["TypeScript", "Python", "SQL"],
        "lang": "TypeScript",
        "lang_color": "#3178c6",
        "icon": "layers",
    },
]

GRAPHQL_QUERY = """
query($login: String!) {
  user(login: $login) {
    login
    name
    followers { totalCount }
    repositories(first: 100, privacy: PUBLIC, isFork: false, orderBy: {field: STARGAZERS, direction: DESC}) {
      totalCount
      nodes {
        name
        description
        stargazerCount
        forkCount
        homepageUrl
        primaryLanguage { name color }
        languages(first: 8, orderBy: {field: SIZE, direction: DESC}) {
          edges { size node { name color } }
        }
      }
    }
    contributionsCollection {
      totalCommitContributions
      totalPullRequestContributions
      totalIssueContributions
      totalRepositoryContributions
      restrictedContributionsCount
      contributionCalendar {
        totalContributions
        weeks {
          contributionDays {
            date
            contributionCount
          }
        }
      }
    }
  }
}
"""

EXCLUDED_LANGS = {"Batchfile", "PowerShell", "Shell", "Dockerfile", "Procfile", "Makefile"}


def esc(text: str) -> str:
    return html.escape(str(text), quote=True)


def approx_text_w(text: str, font_size: float, mono: bool = False) -> float:
    factor = 0.62 if mono else 0.56
    return len(text) * font_size * factor


def fetch_github_data(login: str, token: str) -> dict[str, Any]:
    payload = json.dumps({"query": GRAPHQL_QUERY, "variables": {"login": login}}).encode("utf-8")
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=payload,
        headers={
            "Authorization": f"bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": "MurasoliB-profile-generator",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"GitHub GraphQL HTTP {e.code}: {e.read().decode('utf-8', errors='replace')}") from e
    if "errors" in data:
        raise RuntimeError(f"GitHub GraphQL errors: {data['errors']}")
    return data["data"]["user"]


def compute_metrics(user: dict[str, Any]) -> dict[str, Any]:
    repos = user["repositories"]["nodes"]
    cc = user["contributionsCollection"]
    cal = cc["contributionCalendar"]
    weeks = cal["weeks"]
    days = [d for w in weeks for d in w["contributionDays"]]

    total_stars = sum(r.get("stargazerCount", 0) for r in repos)
    total_forks = sum(r.get("forkCount", 0) for r in repos)
    public_repo_count = user["repositories"]["totalCount"]
    repo_stars = {r["name"]: r.get("stargazerCount", 0) for r in repos}

    # Streaks
    longest_streak = 0
    running = 0
    for d in days:
        if d["contributionCount"] > 0:
            running += 1
            if running > longest_streak:
                longest_streak = running
        else:
            running = 0

    current_streak = 0
    for idx in range(len(days) - 1, -1, -1):
        if days[idx]["contributionCount"] > 0:
            current_streak += 1
        elif idx == len(days) - 1:
            # Allow today to have 0 commits so far without breaking streak
            continue
        else:
            break

    active_days = sum(1 for d in days if d["contributionCount"] > 0)
    weekly_totals = [sum(d["contributionCount"] for d in w["contributionDays"]) for w in weeks]
    # Take the last 24 weeks for a clean sparkline bar chart
    spark_weeks = weekly_totals[-24:]

    # Language bytes across non-profile public repos
    lang_bytes: dict[str, int] = defaultdict(int)
    lang_colors: dict[str, str] = {}
    for r in repos:
        if r["name"].lower() == user["login"].lower():
            continue
        for edge in r.get("languages", {}).get("edges", []):
            name = edge["node"]["name"]
            if name in EXCLUDED_LANGS:
                continue
            lang_bytes[name] += edge["size"]
            lang_colors[name] = edge["node"].get("color") or "#64748b"

    total_bytes = sum(lang_bytes.values()) or 1
    top_langs = [
        {"name": name, "pct": size * 100.0 / total_bytes, "color": lang_colors[name]}
        for name, size in sorted(lang_bytes.items(), key=lambda x: -x[1])[:5]
    ]

    return {
        "login": user["login"],
        "name": user.get("name") or user["login"],
        "public_repos": public_repo_count,
        "total_stars": total_stars,
        "total_forks": total_forks,
        "repo_stars": repo_stars,
        "total_contributions": cal["totalContributions"],
        "commits": cc["totalCommitContributions"],
        "prs": cc["totalPullRequestContributions"],
        "issues": cc["totalIssueContributions"],
        "active_days": active_days,
        "current_streak": current_streak,
        "longest_streak": longest_streak,
        "spark_weeks": spark_weeks,
        "top_langs": top_langs,
        "updated_at": datetime.now(timezone.utc).strftime("%b %d, %Y"),
    }


def icon_svg(name: str, x: float, y: float, color: str, size: float = 18) -> str:
    """Simple crisp stroke icons (Lucide-inspired) positioned inside a rounded badge."""
    s = size / 24.0
    paths = {
        "calendar": (
            '<rect x="3" y="4" width="18" height="18" rx="3"/>'
            '<line x1="16" y1="2" x2="16" y2="6"/>'
            '<line x1="8" y1="2" x2="8" y2="6"/>'
            '<line x1="3" y1="10" x2="21" y2="10"/>'
        ),
        "cpu": (
            '<rect x="6" y="6" width="12" height="12" rx="2"/>'
            '<rect x="9.5" y="9.5" width="5" height="5" rx="0.5"/>'
            '<path d="M9 2v4M15 2v4M9 18v4M15 18v4M2 9h4M2 15h4M18 9h4M18 15h4"/>'
        ),
        "waves": (
            '<path d="M2 7c2 0 2.5-2 5-2s3 2 5 2 2.5-2 5-2 3 2 5 2"/>'
            '<path d="M2 13c2 0 2.5-2 5-2s3 2 5 2 2.5-2 5-2 3 2 5 2"/>'
            '<path d="M2 19c2 0 2.5-2 5-2s3 2 5 2 2.5-2 5-2 3 2 5 2"/>'
        ),
        "search": (
            '<circle cx="11" cy="11" r="7"/>'
            '<path d="M20 20l-4-4"/>'
            '<path d="M8 11h6M11 8v6"/>'
        ),
        "eye": (
            '<path d="M2 12s3.8-7 10-7 10 7 10 7-3.8 7-10 7-10-7-10-7z"/>'
            '<circle cx="12" cy="12" r="3"/>'
        ),
        "layers": (
            '<polygon points="12 3 22 8 12 13 2 8 12 3"/>'
            '<polyline points="2 13 12 18 22 13"/>'
            '<polyline points="2 17.5 12 22.5 22 17.5"/>'
        ),
        "code": '<polyline points="16 18 22 12 16 6"/><polyline points="8 6 2 12 8 18"/>',
        "globe": (
            '<circle cx="12" cy="12" r="9"/>'
            '<path d="M3 12h18M12 3a14 14 0 0 1 0 18M12 3a14 14 0 0 0 0 18"/>'
        ),
        "db": (
            '<ellipse cx="12" cy="5.5" rx="8" ry="3"/>'
            '<path d="M4 5.5v13c0 1.66 3.58 3 8 3s8-1.34 8-3v-13"/>'
            '<path d="M4 12c0 1.66 3.58 3 8 3s8-1.34 8-3"/>'
        ),
        "spark": (
            '<path d="M12 3l2.1 5.6L20 11l-5.9 2.4L12 19l-2.1-5.6L4 11l5.9-2.4L12 3z"/>'
        ),
    }
    body = paths.get(name, paths["code"])
    return (
        f'<g transform="translate({x:.1f},{y:.1f}) scale({s:.4f})" '
        f'fill="none" stroke="{color}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        f"{body}</g>"
    )


# ---------------------------------------------------------------------------
# 1. Hero Banner SVG (1200 x 320)
# ---------------------------------------------------------------------------

def render_hero(theme: str) -> str:
    t = THEMES[theme]
    W, H = 1200, 320
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="Murasoli Balaji - Full-Stack and AI Engineer">
  <defs>
    <linearGradient id="accentGrad" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{t['accent']}"/>
      <stop offset="55%" stop-color="{t['accent_2']}"/>
      <stop offset="100%" stop-color="{t['accent_3']}"/>
    </linearGradient>
    <linearGradient id="borderShine" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="{t['accent']}" stop-opacity="0.55"/>
      <stop offset="45%" stop-color="{t['border']}" stop-opacity="1"/>
      <stop offset="100%" stop-color="{t['accent_2']}" stop-opacity="0.45"/>
    </linearGradient>
    <radialGradient id="orb1" cx="18%" cy="18%" r="48%">
      <stop offset="0%" stop-color="{t['accent']}" stop-opacity="{t['glow_opacity']}"/>
      <stop offset="100%" stop-color="{t['accent']}" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="orb2" cx="86%" cy="84%" r="44%">
      <stop offset="0%" stop-color="{t['accent_2']}" stop-opacity="{t['glow2_opacity']}"/>
      <stop offset="100%" stop-color="{t['accent_2']}" stop-opacity="0"/>
    </radialGradient>
    <pattern id="dotGrid" width="24" height="24" patternUnits="userSpaceOnUse">
      <circle cx="2" cy="2" r="1" fill="{t['dot']}" opacity="0.55"/>
    </pattern>
    <clipPath id="heroClip">
      <rect x="0.5" y="0.5" width="{W - 1}" height="{H - 1}" rx="18"/>
    </clipPath>
  </defs>
  <style>
    .fade1 {{ opacity: 0; animation: rise 0.65s ease-out 0.05s forwards; }}
    .fade2 {{ opacity: 0; animation: rise 0.65s ease-out 0.18s forwards; }}
    .fade3 {{ opacity: 0; animation: rise 0.65s ease-out 0.30s forwards; }}
    .pulse {{ animation: pulse 2.2s ease-in-out infinite; transform-origin: center; }}
    .cursor {{ animation: blink 1.1s steps(1) infinite; }}
    @keyframes rise {{
      from {{ opacity: 0; transform: translateY(8px); }}
      to   {{ opacity: 1; transform: translateY(0); }}
    }}
    @keyframes pulse {{
      0%, 100% {{ opacity: 1; }}
      50%      {{ opacity: 0.38; }}
    }}
    @keyframes blink {{
      0%, 49%  {{ opacity: 1; }}
      50%, 100% {{ opacity: 0; }}
    }}
  </style>

  <!-- Card frame & ambient layers -->
  <g clip-path="url(#heroClip)">
    <rect width="{W}" height="{H}" fill="{t['bg']}"/>
    <rect width="{W}" height="{H}" fill="url(#dotGrid)"/>
    <rect width="{W}" height="{H}" fill="url(#orb1)"/>
    <rect width="{W}" height="{H}" fill="url(#orb2)"/>
    <!-- Crisp top hairline accent -->
    <rect x="0" y="0" width="{W}" height="3" fill="url(#accentGrad)"/>
    <!-- Subtle diagonal architectural rings -->
    <circle cx="1090" cy="40" r="190" fill="none" stroke="{t['border']}" stroke-width="1" opacity="0.55"/>
    <circle cx="1090" cy="40" r="135" fill="none" stroke="{t['accent']}" stroke-width="1" opacity="0.16" stroke-dasharray="6 8"/>
  </g>
  <rect x="0.75" y="0.75" width="{W - 1.5}" height="{H - 1.5}" rx="18" fill="none" stroke="url(#borderShine)" stroke-width="1.25"/>

  <!-- Left column: identity -->
  <g class="fade1">
    <!-- Status pill -->
    <rect x="52" y="46" width="292" height="30" rx="15" fill="{t['card']}" stroke="{t['border']}" stroke-width="1"/>
    <circle cx="70" cy="61" r="4" fill="{t['green']}" class="pulse"/>
    <circle cx="70" cy="61" r="8" fill="{t['green']}" opacity="0.18"/>
    <text x="84" y="65.5" font-family="{MONO}" font-size="12" font-weight="600" fill="{t['text_sec']}">OPEN TO COLLABS · TAMIL NADU, IN</text>
  </g>

  <g class="fade2">
    <text x="52" y="138" font-family="{SANS}" font-size="58" font-weight="800" letter-spacing="-1.6" fill="{t['text']}">Murasoli <tspan fill="url(#accentGrad)">Balaji</tspan></text>
    <text x="54" y="172" font-family="{SANS}" font-size="19" font-weight="600" fill="{t['text_sec']}">Full-Stack Developer &amp; AI Engineer</text>
    <text x="54" y="196" font-family="{SANS}" font-size="15.5" font-weight="500" fill="{t['text_muted']}">B.Tech Information Technology · Kongu Engineering College</text>
  </g>

  <!-- Subtle capability pills -->
  <g class="fade3">
    <rect x="52" y="220" width="142" height="34" rx="10" fill="{t['pill_bg']}" stroke="{t['pill_border']}" stroke-width="1"/>
    <circle cx="70" cy="237" r="3.5" fill="{t['accent']}"/>
    <text x="82" y="241.5" font-family="{MONO}" font-size="12.5" font-weight="600" fill="{t['text']}">Applied AI</text>

    <rect x="206" y="220" width="152" height="34" rx="10" fill="{t['pill_bg']}" stroke="{t['pill_border']}" stroke-width="1"/>
    <circle cx="224" cy="237" r="3.5" fill="{t['accent_2']}"/>
    <text x="236" y="241.5" font-family="{MONO}" font-size="12.5" font-weight="600" fill="{t['text']}">Full-Stack Web</text>

    <rect x="370" y="220" width="166" height="34" rx="10" fill="{t['pill_bg']}" stroke="{t['pill_border']}" stroke-width="1"/>
    <circle cx="388" cy="237" r="3.5" fill="{t['accent_3']}"/>
    <text x="400" y="241.5" font-family="{MONO}" font-size="12.5" font-weight="600" fill="{t['text']}">GIS &amp; Simulation</text>

    <text x="54" y="284" font-family="{MONO}" font-size="12.5" fill="{t['text_muted']}">$ echo &quot;I can do this all day.&quot;<tspan class="cursor" fill="{t['accent']}"> ▍</tspan></text>
  </g>

  <!-- Right column: Terminal JSON card -->
  <g class="fade2">
    <rect x="752" y="52" width="396" height="218" rx="14" fill="{t['card']}" stroke="{t['border_strong']}" stroke-width="1"/>
    <!-- Window chrome -->
    <rect x="752" y="52" width="396" height="36" rx="14" fill="{t['card_alt']}"/>
    <rect x="752" y="74" width="396" height="14" fill="{t['card_alt']}"/>
    <line x1="752" y1="88" x2="1148" y2="88" stroke="{t['border']}" stroke-width="1"/>
    <circle cx="774" cy="70" r="5" fill="{t['win_close']}"/>
    <circle cx="791" cy="70" r="5" fill="{t['win_min']}"/>
    <circle cx="808" cy="70" r="5" fill="{t['win_max']}"/>
    <text x="950" y="74" text-anchor="middle" font-family="{MONO}" font-size="11.5" fill="{t['text_muted']}">~/murasolib/profile.json</text>

    <!-- JSON body -->
    <g font-family="{MONO}" font-size="13">
      <text x="774" y="116" fill="{t['code_punc']}">{{</text>
      <text x="792" y="140"><tspan fill="{t['code_key']}">&quot;handle&quot;</tspan><tspan fill="{t['code_punc']}">: </tspan><tspan fill="{t['code_str']}">&quot;@MurasoliB&quot;</tspan><tspan fill="{t['code_punc']}">,</tspan></text>
      <text x="792" y="164"><tspan fill="{t['code_key']}">&quot;stack&quot;</tspan><tspan fill="{t['code_punc']}">: </tspan><tspan fill="{t['code_punc']}">[</tspan><tspan fill="{t['code_str']}">&quot;Python&quot;</tspan><tspan fill="{t['code_punc']}">, </tspan><tspan fill="{t['code_str']}">&quot;Java&quot;</tspan><tspan fill="{t['code_punc']}">, </tspan><tspan fill="{t['code_str']}">&quot;TS&quot;</tspan><tspan fill="{t['code_punc']}">],</tspan></text>
      <text x="792" y="188"><tspan fill="{t['code_key']}">&quot;building&quot;</tspan><tspan fill="{t['code_punc']}">: </tspan><tspan fill="{t['code_str']}">&quot;Cadence &amp; ULTRON AI&quot;</tspan><tspan fill="{t['code_punc']}">,</tspan></text>
      <text x="792" y="212"><tspan fill="{t['code_key']}">&quot;portfolio&quot;</tspan><tspan fill="{t['code_punc']}">: </tspan><tspan fill="{t['code_str']}">&quot;murasolib.github.io&quot;</tspan><tspan fill="{t['code_punc']}">,</tspan></text>
      <text x="792" y="236"><tspan fill="{t['code_key']}">&quot;shipping&quot;</tspan><tspan fill="{t['code_punc']}">: </tspan><tspan fill="{t['code_num']}">true</tspan></text>
      <text x="774" y="256" fill="{t['code_punc']}">}}</text>
    </g>
  </g>
</svg>'''


# ---------------------------------------------------------------------------
# 2. Flagship Project Bento Card SVG (586 x 196)
# ---------------------------------------------------------------------------

def render_project_card(project: dict[str, Any], stars: int, theme: str) -> str:
    t = THEMES[theme]
    W, H = 586, 196

    # Top-right badge
    if project["tag_kind"] == "live":
        badge_w = 72
        bx = W - 26 - badge_w
        badge_svg = (
            f'<rect x="{bx}" y="26" width="{badge_w}" height="24" rx="12" fill="{t["green_soft"]}" stroke="{t["green"]}" stroke-opacity="0.4" stroke-width="1"/>'
            f'<circle cx="{bx + 15}" cy="38" r="3.5" fill="{t["green"]}"/>'
            f'<text x="{bx + 25}" y="42" font-family="{MONO}" font-size="11" font-weight="700" fill="{t["green_text"]}">LIVE</text>'
        )
    elif project["tag_kind"] == "stars" and stars > 0:
        label = f"★ {stars}"
        badge_w = 56
        bx = W - 26 - badge_w
        badge_svg = (
            f'<rect x="{bx}" y="26" width="{badge_w}" height="24" rx="12" fill="{t["pill_bg"]}" stroke="{t["pill_border"]}" stroke-width="1"/>'
            f'<text x="{bx + badge_w / 2:.1f}" y="42" text-anchor="middle" font-family="{MONO}" font-size="11.5" font-weight="700" fill="{t["gold"]}">{esc(label)}</text>'
        )
    else:
        label = project["tag"]
        badge_w = max(56, int(approx_text_w(label, 10.5, mono=True) + 22))
        bx = W - 26 - badge_w
        badge_svg = (
            f'<rect x="{bx}" y="26" width="{badge_w}" height="24" rx="12" fill="{t["accent_soft"]}" stroke="{t["accent"]}" stroke-opacity="0.35" stroke-width="1"/>'
            f'<text x="{bx + badge_w / 2:.1f}" y="42" text-anchor="middle" font-family="{MONO}" font-size="10.5" font-weight="700" fill="{t["accent_text"]}">{esc(label)}</text>'
        )

    # Bottom tech pills
    px = 26
    pills_svg = []
    for pill in project["pills"]:
        pw = max(56, int(approx_text_w(pill, 11, mono=True) + 22))
        pills_svg.append(
            f'<rect x="{px}" y="146" width="{pw}" height="25" rx="8" fill="{t["pill_bg"]}" stroke="{t["pill_border"]}" stroke-width="1"/>'
            f'<text x="{px + pw / 2:.1f}" y="162.5" text-anchor="middle" font-family="{MONO}" font-size="11" font-weight="500" fill="{t["text_sec"]}">{esc(pill)}</text>'
        )
        px += pw + 8

    short_repo = project["repo"]
    if len(short_repo) > 36:
        short_repo = short_repo[:33] + "…"

    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="{esc(project['title'])}">
  <defs>
    <linearGradient id="topAccent" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{t['accent']}" stop-opacity="0.9"/>
      <stop offset="60%" stop-color="{t['accent_2']}" stop-opacity="0.5"/>
      <stop offset="100%" stop-color="{t['accent_2']}" stop-opacity="0"/>
    </linearGradient>
    <clipPath id="cardClip">
      <rect x="0.5" y="0.5" width="{W - 1}" height="{H - 1}" rx="15"/>
    </clipPath>
  </defs>

  <g clip-path="url(#cardClip)">
    <rect width="{W}" height="{H}" fill="{t['card']}"/>
    <rect x="0" y="0" width="260" height="2.5" fill="url(#topAccent)"/>
  </g>
  <rect x="0.75" y="0.75" width="{W - 1.5}" height="{H - 1.5}" rx="15" fill="none" stroke="{t['border']}" stroke-width="1.25"/>

  <!-- Icon badge -->
  <rect x="26" y="24" width="40" height="40" rx="11" fill="{t['card_alt']}" stroke="{t['pill_border']}" stroke-width="1"/>
  {icon_svg(project["icon"], 36.5, 34.5, t["accent_text"], size=19)}

  <!-- Title & repo path -->
  <text x="80" y="42" font-family="{SANS}" font-size="18.5" font-weight="700" fill="{t['text']}">{esc(project['title'])}</text>
  <text x="80" y="60" font-family="{MONO}" font-size="11.2" fill="{t['text_muted']}">{esc(short_repo)}</text>

  {badge_svg}

  <!-- Description -->
  <text x="26" y="102" font-family="{SANS}" font-size="14" fill="{t['text_sec']}">{esc(project['line1'])}</text>
  <text x="26" y="122" font-family="{SANS}" font-size="14" fill="{t['text_sec']}">{esc(project['line2'])}</text>

  <!-- Tech pills -->
  {''.join(pills_svg)}

  <!-- Language + arrow -->
  <circle cx="{W - 140}" cy="158.5" r="4.5" fill="{project['lang_color']}"/>
  <text x="{W - 130}" y="162.5" font-family="{MONO}" font-size="11" font-weight="600" fill="{t['text_sec']}">{esc(project['lang'])}</text>
  <text x="{W - 26}" y="162.5" text-anchor="end" font-family="{SANS}" font-size="14" font-weight="700" fill="{t['accent_text']}">→</text>
</svg>'''


# ---------------------------------------------------------------------------
# 3. Live Telemetry Bento Dashboard SVG (1200 x 244)
# ---------------------------------------------------------------------------

def render_stats(m: dict[str, Any], theme: str) -> str:
    t = THEMES[theme]
    W, H = 1200, 244

    # 4 bento cards with 16px gaps: width = (1200 - 3*16) / 4 = 288
    cw = 288
    gap = 16
    x0 = 0
    x1 = cw + gap
    x2 = (cw + gap) * 2
    x3 = (cw + gap) * 3

    # Sparkline bars for Card 1 (24 weekly totals, exactly 240px wide inside 288px card)
    spark = m["spark_weeks"]
    max_s = max(spark) if spark and max(spark) > 0 else 1
    bar_w = 7.4
    bar_gap = 2.7
    spark_base_y = 200
    spark_max_h = 56
    bars = []
    for i, val in enumerate(spark):
        h = max(3, int(round((val / max_s) * spark_max_h))) if val > 0 else 3
        bx = x0 + 24 + i * (bar_w + bar_gap)
        by = spark_base_y - h
        fill = t["spark_bar_hi"] if val == max_s and val > 0 else (t["accent_2"] if val >= max_s * 0.45 else t["spark_bar"])
        bars.append(f'<rect x="{bx:.1f}" y="{by}" width="{bar_w}" height="{h}" rx="2.5" fill="{fill}"/>')

    # Streak circular gauge for Card 3
    streak_pct = min(1.0, m["current_streak"] / 30.0) if m["current_streak"] > 0 else 0.0
    radius = 36
    circ = 2 * math.pi * radius
    dash = circ * streak_pct
    gx = x2 + 66
    gy = 148

    # Language stacked bar + legend for Card 4
    langs = m["top_langs"]
    bar_total_w = cw - 48
    lx = x3 + 24
    seg_svg = []
    legend_svg = []
    for idx, lang in enumerate(langs):
        sw = max(4, bar_total_w * (lang["pct"] / 100.0))
        if idx == len(langs) - 1:
            sw = (x3 + 24 + bar_total_w) - lx
        seg_svg.append(f'<rect x="{lx:.1f}" y="76" width="{max(0, sw):.1f}" height="10" fill="{lang["color"]}"/>')
        lx += sw

        row_y = 114 + idx * 24
        legend_svg.append(
            f'<circle cx="{x3 + 30}" cy="{row_y - 4}" r="4.5" fill="{lang["color"]}"/>'
            f'<text x="{x3 + 44}" y="{row_y}" font-family="{SANS}" font-size="13" font-weight="600" fill="{t["text"]}">{esc(lang["name"])}</text>'
            f'<text x="{x3 + cw - 24}" y="{row_y}" text-anchor="end" font-family="{MONO}" font-size="12" fill="{t["text_sec"]}">{lang["pct"]:.1f}%</text>'
        )

    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="GitHub live developer telemetry for {esc(m['login'])}">
  <defs>
    <linearGradient id="accentGrad" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{t['accent']}"/>
      <stop offset="100%" stop-color="{t['accent_2']}"/>
    </linearGradient>
    <clipPath id="langBarClip">
      <rect x="{x3 + 24}" y="76" width="{bar_total_w}" height="10" rx="5"/>
    </clipPath>
  </defs>

  <!-- Card 1: Total Contributions + 24-week sparkline -->
  <rect x="{x0 + 0.75}" y="0.75" width="{cw - 1.5}" height="{H - 1.5}" rx="15" fill="{t['card']}" stroke="{t['border']}" stroke-width="1.25"/>
  <text x="{x0 + 24}" y="38" font-family="{MONO}" font-size="11" font-weight="700" letter-spacing="0.8" fill="{t['text_muted']}">CONTRIBUTIONS · 12M</text>
  <text x="{x0 + 24}" y="90" font-family="{SANS}" font-size="44" font-weight="800" letter-spacing="-1.5" fill="{t['text']}">{m['total_contributions']}</text>
  <text x="{x0 + 24}" y="114" font-family="{SANS}" font-size="12" fill="{t['text_sec']}">{m['active_days']} active days · {esc(m['updated_at'])}</text>
  {''.join(bars)}
  <text x="{x0 + 24}" y="224" font-family="{MONO}" font-size="10.5" fill="{t['text_muted']}">last 24 weeks</text>
  <text x="{x0 + cw - 24}" y="224" text-anchor="end" font-family="{MONO}" font-size="10.5" fill="{t['accent_text']}">peak {max_s}/wk</text>

  <!-- Card 2: Engineering Snapshot -->
  <rect x="{x1 + 0.75}" y="0.75" width="{cw - 1.5}" height="{H - 1.5}" rx="15" fill="{t['card']}" stroke="{t['border']}" stroke-width="1.25"/>
  <text x="{x1 + 24}" y="38" font-family="{MONO}" font-size="11" font-weight="700" letter-spacing="0.8" fill="{t['text_muted']}">GITHUB OVERVIEW</text>

  <rect x="{x1 + 24}" y="60" width="114" height="72" rx="11" fill="{t['card_alt']}" stroke="{t['pill_border']}" stroke-width="1"/>
  <text x="{x1 + 40}" y="96" font-family="{SANS}" font-size="28" font-weight="800" fill="{t['text']}">{m['public_repos']}</text>
  <text x="{x1 + 40}" y="118" font-family="{MONO}" font-size="11" fill="{t['text_muted']}">Public Repos</text>

  <rect x="{x1 + 150}" y="60" width="114" height="72" rx="11" fill="{t['card_alt']}" stroke="{t['pill_border']}" stroke-width="1"/>
  <text x="{x1 + 166}" y="96" font-family="{SANS}" font-size="28" font-weight="800" fill="{t['gold']}">{m['total_stars']}</text>
  <text x="{x1 + 166}" y="118" font-family="{MONO}" font-size="11" fill="{t['text_muted']}">Total Stars</text>

  <rect x="{x1 + 24}" y="146" width="114" height="72" rx="11" fill="{t['card_alt']}" stroke="{t['pill_border']}" stroke-width="1"/>
  <text x="{x1 + 40}" y="182" font-family="{SANS}" font-size="28" font-weight="800" fill="{t['accent_text']}">{m['commits']}</text>
  <text x="{x1 + 40}" y="204" font-family="{MONO}" font-size="11" fill="{t['text_muted']}">Commits</text>

  <rect x="{x1 + 150}" y="146" width="114" height="72" rx="11" fill="{t['card_alt']}" stroke="{t['pill_border']}" stroke-width="1"/>
  <text x="{x1 + 166}" y="182" font-family="{SANS}" font-size="28" font-weight="800" fill="{t['accent_3']}">{m['prs']}</text>
  <text x="{x1 + 166}" y="204" font-family="{MONO}" font-size="11" fill="{t['text_muted']}">Pull Requests</text>

  <!-- Card 3: Streak Gauge -->
  <rect x="{x2 + 0.75}" y="0.75" width="{cw - 1.5}" height="{H - 1.5}" rx="15" fill="{t['card']}" stroke="{t['border']}" stroke-width="1.25"/>
  <text x="{x2 + 24}" y="38" font-family="{MONO}" font-size="11" font-weight="700" letter-spacing="0.8" fill="{t['text_muted']}">CONTRIBUTION STREAK</text>
  <text x="{x2 + 24}" y="76" font-family="{SANS}" font-size="16" font-weight="700" fill="{t['text']}">Momentum</text>
  <text x="{x2 + 24}" y="95" font-family="{SANS}" font-size="12.5" fill="{t['text_sec']}">Consistent daily shipping</text>

  <circle cx="{gx}" cy="{gy}" r="{radius}" fill="none" stroke="{t['bar_track']}" stroke-width="8"/>
  <circle cx="{gx}" cy="{gy}" r="{radius}" fill="none" stroke="url(#accentGrad)" stroke-width="8" stroke-linecap="round"
          stroke-dasharray="{dash:.1f} {circ:.1f}" transform="rotate(-90 {gx} {gy})"/>
  <text x="{gx}" y="{gy + 8}" text-anchor="middle" font-family="{SANS}" font-size="24" font-weight="800" fill="{t['text']}">{m['current_streak']}</text>

  <text x="{x2 + 124}" y="138" font-family="{SANS}" font-size="15" font-weight="700" fill="{t['text']}">{m['current_streak']}-day current</text>
  <text x="{x2 + 124}" y="158" font-family="{SANS}" font-size="12.5" fill="{t['text_sec']}">Longest streak: {m['longest_streak']}d</text>
  <rect x="{x2 + 124}" y="168" width="108" height="22" rx="11" fill="{t['green_soft']}" stroke="{t['green']}" stroke-opacity="0.35" stroke-width="1"/>
  <text x="{x2 + 178}" y="183" text-anchor="middle" font-family="{MONO}" font-size="10.5" font-weight="700" fill="{t['green_text']}">STREAK ACTIVE</text>

  <text x="{x2 + 24}" y="224" font-family="{MONO}" font-size="10.5" fill="{t['text_muted']}">live via GitHub Actions</text>

  <!-- Card 4: Languages -->
  <rect x="{x3 + 0.75}" y="0.75" width="{cw - 1.5}" height="{H - 1.5}" rx="15" fill="{t['card']}" stroke="{t['border']}" stroke-width="1.25"/>
  <text x="{x3 + 24}" y="38" font-family="{MONO}" font-size="11" font-weight="700" letter-spacing="0.8" fill="{t['text_muted']}">TOP LANGUAGES</text>
  <text x="{x3 + 24}" y="60" font-family="{SANS}" font-size="12.5" fill="{t['text_sec']}">Across public repositories</text>
  <rect x="{x3 + 24}" y="76" width="{bar_total_w}" height="10" rx="5" fill="{t['bar_track']}"/>
  <g clip-path="url(#langBarClip)">
    {''.join(seg_svg)}
  </g>
  {''.join(legend_svg)}
</svg>'''


# ---------------------------------------------------------------------------
# 4. Architecture & Capabilities Bento Stack SVG (1200 x 196)
# ---------------------------------------------------------------------------

def render_stack(theme: str) -> str:
    t = THEMES[theme]
    W, H = 1200, 196
    cw = 288
    gap = 16
    cols = [
        {
            "icon": "code",
            "title": "Languages",
            "sub": "Core & problem solving",
            "color": t["accent"],
            "items": ["Python", "Java", "TypeScript", "JavaScript", "C", "Dart"],
        },
        {
            "icon": "globe",
            "title": "Full-Stack",
            "sub": "Web & API engineering",
            "color": t["accent_2"],
            "items": ["React", "Svelte", "FastAPI", "Node.js", "Express", "Tailwind"],
        },
        {
            "icon": "db",
            "title": "Data & Cloud",
            "sub": "Storage & deployment",
            "color": t["accent_3"],
            "items": ["PostgreSQL", "MySQL", "MongoDB", "Firebase", "Docker", "Linux"],
        },
        {
            "icon": "spark",
            "title": "AI & Spatial",
            "sub": "ML, voice & GIS tooling",
            "color": t["green"],
            "items": ["PyTorch", "OpenCV", "Groq API", "OR-Tools", "GIS/DEM", "Flutter"],
        },
    ]

    cards = []
    for i, col in enumerate(cols):
        cx = i * (cw + gap)
        cards.append(
            f'<rect x="{cx + 0.75}" y="0.75" width="{cw - 1.5}" height="{H - 1.5}" rx="15" fill="{t["card"]}" stroke="{t["border"]}" stroke-width="1.25"/>'
            f'<rect x="{cx + 22}" y="22" width="34" height="34" rx="10" fill="{t["card_alt"]}" stroke="{t["pill_border"]}" stroke-width="1"/>'
            f'{icon_svg(col["icon"], cx + 30, 30, col["color"], size=18)}'
            f'<text x="{cx + 68}" y="37" font-family="{SANS}" font-size="16" font-weight="700" fill="{t["text"]}">{esc(col["title"])}</text>'
            f'<text x="{cx + 68}" y="53" font-family="{SANS}" font-size="11.5" fill="{t["text_muted"]}">{esc(col["sub"])}</text>'
            f'<line x1="{cx + 22}" y1="74" x2="{cx + cw - 22}" y2="74" stroke="{t["border"]}" stroke-width="1"/>'
        )
        # 2 rows x 3 pills (width 76, gap 8 => 3*76 + 2*8 = 244 == 288 - 44)
        pw = 76
        ph = 32
        for j, item in enumerate(col["items"]):
            r = j // 3
            c = j % 3
            px = cx + 22 + c * (pw + 8)
            py = 92 + r * (ph + 12)
            cards.append(
                f'<rect x="{px}" y="{py}" width="{pw}" height="{ph}" rx="9" fill="{t["pill_bg"]}" stroke="{t["pill_border"]}" stroke-width="1"/>'
                f'<text x="{px + pw / 2:.1f}" y="{py + 20.5}" text-anchor="middle" font-family="{MONO}" font-size="10.5" font-weight="600" fill="{t["text_sec"]}">{esc(item)}</text>'
            )

    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="Technology Stack">
  {''.join(cards)}
</svg>'''


# ---------------------------------------------------------------------------
# 5. Minimal Editorial Footer SVG (1200 x 96)
# ---------------------------------------------------------------------------

def render_footer(theme: str) -> str:
    t = THEMES[theme]
    W, H = 1200, 96
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="Build. Ship. Iterate.">
  <defs>
    <linearGradient id="footLine" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{t['accent']}" stop-opacity="0"/>
      <stop offset="30%" stop-color="{t['accent']}" stop-opacity="0.85"/>
      <stop offset="70%" stop-color="{t['accent_2']}" stop-opacity="0.85"/>
      <stop offset="100%" stop-color="{t['accent_2']}" stop-opacity="0"/>
    </linearGradient>
    <pattern id="footDots" width="22" height="22" patternUnits="userSpaceOnUse">
      <circle cx="2" cy="2" r="0.9" fill="{t['dot']}" opacity="0.45"/>
    </pattern>
    <clipPath id="footClip">
      <rect x="0.5" y="0.5" width="{W - 1}" height="{H - 1}" rx="16"/>
    </clipPath>
  </defs>
  <g clip-path="url(#footClip)">
    <rect width="{W}" height="{H}" fill="{t['card']}"/>
    <rect width="{W}" height="{H}" fill="url(#footDots)"/>
    <rect x="0" y="0" width="{W}" height="2" fill="url(#footLine)"/>
  </g>
  <rect x="0.75" y="0.75" width="{W - 1.5}" height="{H - 1.5}" rx="16" fill="none" stroke="{t['border']}" stroke-width="1"/>
  <text x="{W / 2:.0f}" y="44" text-anchor="middle" font-family="{SANS}" font-size="16" font-weight="700" letter-spacing="3.5" fill="{t['text']}">BUILD · SHIP · ITERATE</text>
  <text x="{W / 2:.0f}" y="68" text-anchor="middle" font-family="{MONO}" font-size="11.5" fill="{t['text_muted']}">Crafted by Murasoli Balaji · Live metrics updated daily via GitHub Actions</text>
</svg>'''


def write_svg(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content.strip() + "\n", encoding="utf-8", newline="\n")


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate MurasoliB profile SVGs.")
    parser.add_argument("--input", help="Path to saved GitHub GraphQL JSON response.")
    parser.add_argument("--user", default="MurasoliB", help="GitHub username for live API fetch.")
    parser.add_argument("--output-dir", default="assets", help="Output directory for SVG files.")
    args = parser.parse_args()

    if args.input:
        raw = json.loads(Path(args.input).read_text(encoding="utf-8-sig"))
        user_data = raw["data"]["user"] if "data" in raw else raw["user"]
    else:
        token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
        if not token:
            print("Error: Provide --input JSON or set GITHUB_TOKEN.", file=sys.stderr)
            return 1
        user_data = fetch_github_data(args.user, token)

    metrics = compute_metrics(user_data)
    out = Path(args.output_dir)

    for theme in ("dark", "light"):
        write_svg(out / f"hero-{theme}.svg", render_hero(theme))
        write_svg(out / f"stats-{theme}.svg", render_stats(metrics, theme))
        write_svg(out / f"stack-{theme}.svg", render_stack(theme))
        write_svg(out / f"footer-{theme}.svg", render_footer(theme))
        for proj in FEATURED_PROJECTS:
            stars = metrics["repo_stars"].get(proj["repo"], 0)
            write_svg(out / "projects" / f"{proj['slug']}-{theme}.svg", render_project_card(proj, stars, theme))

    print(
        f"Generated {4 * 2 + len(FEATURED_PROJECTS) * 2} SVGs in {out} "
        f"(repos={metrics['public_repos']}, stars={metrics['total_stars']}, "
        f"contributions={metrics['total_contributions']}, streak={metrics['current_streak']}d)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
