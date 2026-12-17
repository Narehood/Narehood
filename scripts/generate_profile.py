#!/usr/bin/env python3
"""Generate Narehood's Bento Control dark & light GitHub profile SVGs.

Queries GitHub's GraphQL API using GH_TOKEN (private-aware commits, 12-month
contribution calendar, PRs, stars, issues, and top 20 languages including forks
and the qutzl org) and writes matched *-dark.svg and *-light.svg assets under
profile/.
"""

from __future__ import annotations

import html
import json
import os
import urllib.request
import xml.etree.ElementTree as ET
from collections import OrderedDict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

OUT_DIR = Path("profile")
TOKEN = os.environ["GH_TOKEN"]
USERNAME = os.environ.get("GITHUB_REPOSITORY_OWNER") or os.environ.get(
    "USERNAME", "Narehood"
)
INCLUDED_OWNERS = {USERNAME.lower(), "qutzl"}
LANGS_COUNT = 20

EXCLUDED_LANGS = {
    "Rich Text Format",
    "Gettext Catalog",
    "Diff",
    "SVG",
    "XML",
}

FONT_SANS = (
    "-apple-system, BlinkMacSystemFont, 'Segoe UI', 'Noto Sans', "
    "Helvetica, Arial, sans-serif"
)
FONT_MONO = "ui-monospace, SFMono-Regular, Menlo, Consolas, monospace"

# =============================================================================
# Theme palettes (exact GitHub Dark & Light tokens)
# =============================================================================
THEMES: dict[str, dict[str, str]] = {
    "dark": {
        "bg": "#0d1117",
        "surface": "#161b22",
        "surface_alt": "#0b1017",
        "border": "#30363d",
        "border_soft": "#242a32",
        "text": "#e6edf3",
        "muted": "#8b949e",
        "subtle": "#6e7681",
        "accent": "#58a6ff",
        "accent_soft": "#13233a",
        "green": "#3fb950",
        "green_soft": "#12281c",
        "green_border": "#235c35",
        "purple": "#a371f7",
        "purple_soft": "#241939",
        "amber": "#d29922",
        "amber_soft": "#2d2211",
        "cyan": "#39c5cf",
        "cyan_soft": "#102830",
        "rose": "#f778ba",
        "rose_soft": "#2f1928",
        "chip_bg": "#0b111a",
        "matrix_tail": "#1e7a62",
        "matrix_mid": "#3fb950",
        "matrix_bright": "#39c5cf",
        "matrix_head": "#e6ffff",
        "scrim": "#09101a",
    },
    "light": {
        "bg": "#ffffff",
        "surface": "#f6f8fa",
        "surface_alt": "#eff5fb",
        "border": "#d0d7de",
        "border_soft": "#dfe5ec",
        "text": "#1f2328",
        "muted": "#59636e",
        "subtle": "#818b98",
        "accent": "#0969da",
        "accent_soft": "#ddf4ff",
        "green": "#1a7f37",
        "green_soft": "#dafbe1",
        "green_border": "#82e596",
        "purple": "#8250df",
        "purple_soft": "#fbefff",
        "amber": "#9a6700",
        "amber_soft": "#fff8c5",
        "cyan": "#0e7c86",
        "cyan_soft": "#e0f7fa",
        "rose": "#bf3989",
        "rose_soft": "#ffeff7",
        "chip_bg": "#ffffff",
        "matrix_tail": "#7ebcb4",
        "matrix_mid": "#1a7f37",
        "matrix_bright": "#0e7c86",
        "matrix_head": "#0969da",
        "scrim": "#eff5fb",
    },
}

# =============================================================================
# Curated Public & Private/Org Showcase Data
# =============================================================================
PUBLIC_REPOS = [
    {
        "slug": "xenadmin",
        "name": "xenadmin",
        "badge": "ALPHA",
        "badge_tone": "purple",
        "lines": [
            "A modern XCP-ng Center built for contemporary",
            "virtualization workflows.",
        ],
        "lang": "C# / TypeScript",
        "lang_color": "#7355dd",
        "category": "XCP-ng",
    },
    {
        "slug": "narehood-ai",
        "name": "Narehood-AI",
        "badge": "ACTIVE",
        "badge_tone": "green",
        "lines": [
            "Curated Codex and AI agent skills, workflows,",
            "and automation playbooks.",
        ],
        "lang": "AI Skills",
        "lang_color": "#3178c6",
        "category": "Agents",
    },
    {
        "slug": "vm-setup",
        "name": "VM-Setup",
        "badge": "INFRA",
        "badge_tone": "accent",
        "lines": [
            "General Linux & XCP-ng VM provisioning and",
            "baseline setup scripts.",
        ],
        "lang": "Shell",
        "lang_color": "#89e051",
        "category": "Provisioning",
    },
    {
        "slug": "stitch-roku",
        "name": "Stitch-Revitalized-For-Roku",
        "badge": "MEDIA",
        "badge_tone": "amber",
        "lines": [
            "Revitalized Twitch client built natively for",
            "Roku devices.",
        ],
        "lang": "BrightScript",
        "lang_color": "#662D91",
        "category": "Roku App",
    },
]

PUBLIC_MINI_REPOS = [
    {
        "slug": "docker-prep",
        "name": "Docker-Prep",
        "desc": "Docker install & group setup helper",
    },
    {
        "slug": "dotfiles",
        "name": "dotfiles",
        "desc": "Narehood Network Dot Files",
    },
]

PRIVATE_ORG_BUILDS = [
    {
        "name": "Qutzl Sites",
        "badge": "ORG · WEB",
        "tone": "cyan",
        "lines": [
            "Core Qutzl web properties &",
            "production platforms.",
        ],
    },
    {
        "name": "Chef's Kiss",
        "badge": "APP",
        "tone": "amber",
        "lines": [
            "AI recipe import & collection app",
            "from links or recipe cards.",
        ],
    },
    {
        "name": "Quiet Find",
        "badge": "SENIOR GAMES",
        "tone": "accent",
        "lines": [
            "Calm, accessible hidden-object &",
            "puzzle games for older adults.",
        ],
    },
    {
        "name": "Cycling",
        "badge": "FITNESS",
        "tone": "green",
        "lines": [
            "Companion app connecting to",
            "stationary bikes & treadmills.",
        ],
    },
    {
        "name": "Rise",
        "badge": "ALARM",
        "tone": "purple",
        "lines": [
            "Smart alarm app that requires",
            "completing tasks to turn off.",
        ],
    },
    {
        "name": "Offline Arcade",
        "badge": "MOBILE",
        "tone": "rose",
        "lines": [
            "Collection of fully offline",
            "games built for mobile.",
        ],
    },
]

# =============================================================================
# Qutzl 8-bit Pixel Quetzal & Cyan Beetle Sprites (from Qutzl-Sites pixels.js)
# =============================================================================
PIXEL_PALETTE = {
    "a": "#6b5648",
    "c": "#e9e4da",
    "e": "#e2552f",
    "r": "#a8907e",
    "n": "#d9cbb2",
    "m": "#3e322b",
    "k": "#0b0b0b",
    "b": "#67e8f9",
    "h": "#a5f3fc",
    "d": "#0891b2",
    "s": "#cffafe",
}

_Q_HEAD = [
    "..........ee............",
    "............eer.........",
    ".............rrkr.......",
    "............crrrnnnnnnnn",
]

QUETZAL_FRAMES = [
    [
        "........................",
        "a.......................",
        "aa......................",
        ".ar.....................",
        ".arr......ee............",
        "..arr.......eer.........",
        "..arrr.......rrkr.......",
        "...arrr.....crrrnnnnnnnn",
        "...arrrr...cc.mmmm......",
        "....arrrrcccc...........",
        ".....aaccccc............",
        "..aa..aaaa..............",
        "......m..m..............",
        ".....m..m...............",
        "........................",
        "........................",
    ],
    [
        "........................",
        "........................",
        "........................",
        "........................",
        *_Q_HEAD,
        "aaaaaaaa...cc.mmmm......",
        ".rrrrrrrrcccc...........",
        "...rrrrccccc............",
        "..aa..aaaa..............",
        "......m..m..............",
        ".....m..m...............",
        "........................",
        "........................",
    ],
    [
        "........................",
        "........................",
        "........................",
        "........................",
        *_Q_HEAD,
        "...........cc.mmmm......",
        "....aaaaacccc...........",
        "...arrrrccccc...........",
        "..arrrraaaa.............",
        "..arrr.m..m.............",
        ".arr..m..m..............",
        ".ar.....................",
        "a.......................",
    ],
]


def _turn_left(frame: list[str]) -> list[str]:
    w = len(frame[0])
    return ["".join(row[w - 1 - r] for row in frame) for r in range(w)]


BUG_FRAMES = [
    _turn_left(
        [
            "b.....b",
            ".b...b.",
            "..hhh..",
            "b.ddd.b",
            ".dsdsd.",
            "bdsdsdb",
            ".ddddd.",
            "b.ddd.b",
        ]
    ),
    _turn_left(
        [
            ".b...b.",
            ".b...b.",
            "..hhh..",
            ".bdddb.",
            "bdsdsdb",
            ".dsdsd.",
            "bdddddb",
            ".b.d.b.",
        ]
    ),
]


def esc(text: str) -> str:
    return html.escape(text, quote=True)


def sprite_to_rects(
    frame: list[str], px: float, ox: float = 0.0, oy: float = 0.0
) -> str:
    out: list[str] = []
    for y, row in enumerate(frame):
        for x, ch in enumerate(row):
            color = PIXEL_PALETTE.get(ch)
            if not color:
                continue
            rx = ox + x * px
            ry = oy + y * px
            out.append(
                f'<rect x="{rx:.1f}" y="{ry:.1f}" width="{px:.1f}" '
                f'height="{px:.1f}" fill="{color}"/>'
            )
    return "".join(out)


# =============================================================================
# GitHub GraphQL Data Fetcher
# =============================================================================
def graphql(query: str, variables: dict[str, Any] | None = None) -> dict[str, Any]:
    payload: dict[str, Any] = {"query": query}
    if variables:
        payload["variables"] = variables
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {TOKEN}",
            "Content-Type": "application/json",
            "User-Agent": "narehood-profile-generator",
        },
    )
    with urllib.request.urlopen(req) as resp:
        data = json.load(resp)
    if "errors" in data:
        raise RuntimeError(data["errors"])
    return data["data"]


def fetch_profile_data() -> dict[str, Any]:
    # 1. Viewer yearly contributions + full 365-day calendar + issues + createdAt
    viewer_data = graphql(
        """
        query {
          viewer {
            createdAt
            issues { totalCount }
            contributionsCollection {
              totalCommitContributions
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
    )["viewer"]

    cc = viewer_data["contributionsCollection"]
    yearly_commits = (
        cc["totalCommitContributions"] + cc["restrictedContributionsCount"]
    )
    issues_count = viewer_data["issues"]["totalCount"]

    # Calendar analytics: monthly buckets (last 12 months), active days, streaks
    days: list[tuple[str, int]] = []
    for week in cc["contributionCalendar"]["weeks"]:
        for d in week["contributionDays"]:
            days.append((d["date"], d["contributionCount"]))
    days.sort(key=lambda item: item[0])

    active_days = sum(1 for _, c in days if c > 0)
    longest_streak = 0
    running = 0
    for _, c in days:
        if c > 0:
            running += 1
            if running > longest_streak:
                longest_streak = running
        else:
            running = 0

    # Current streak (allowing today to still be 0 if yesterday was active)
    current_streak = 0
    idx = len(days) - 1
    if idx >= 0 and days[idx][1] == 0:
        idx -= 1
    while idx >= 0 and days[idx][1] > 0:
        current_streak += 1
        idx -= 1

    monthly: OrderedDict[str, int] = OrderedDict()
    for date_str, count in days:
        ym = date_str[:7]
        monthly[ym] = monthly.get(ym, 0) + count
    monthly_counts = list(monthly.values())[-12:]
    while len(monthly_counts) < 12:
        monthly_counts.insert(0, 0)

    # 2. Lifetime commits across all account years
    created = datetime.fromisoformat(viewer_data["createdAt"].replace("Z", "+00:00"))
    now = datetime.now(timezone.utc)
    lifetime_commits = 0
    for year in range(created.year, now.year + 1):
        ydata = graphql(
            """
            query($from: DateTime!, $to: DateTime!) {
              viewer {
                contributionsCollection(from: $from, to: $to) {
                  totalCommitContributions
                  restrictedContributionsCount
                }
              }
            }
            """,
            {
                "from": f"{year}-01-01T00:00:00Z",
                "to": f"{year + 1}-01-01T00:00:00Z",
            },
        )["viewer"]["contributionsCollection"]
        lifetime_commits += (
            ydata["totalCommitContributions"] + ydata["restrictedContributionsCount"]
        )

    # 3. PR count across owned repos (including private + forks)
    prs = graphql(
        """
        query($q: String!) {
          search(query: $q, type: ISSUE) { issueCount }
        }
        """,
        {"q": f"user:{USERNAME} type:pr"},
    )["search"]["issueCount"]

    # 4. Owned + org repos (paginated) for stars & top 20 languages
    repo_query = """
        query($login: String!, $after: String) {
          user(login: $login) {
            repositories(ownerAffiliations: [OWNER, ORGANIZATION_MEMBER], first: 100, after: $after) {
              pageInfo { hasNextPage endCursor }
              nodes {
                name
                owner { login }
                stargazerCount
                isFork
                isPrivate
                languages(first: 20, orderBy: { field: SIZE, direction: DESC }) {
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
    repos: list[dict[str, Any]] = []
    after = None
    while True:
        page = graphql(repo_query, {"login": USERNAME, "after": after})["user"][
            "repositories"
        ]
        repos.extend(n for n in page["nodes"] if n)
        if not page["pageInfo"]["hasNextPage"]:
            break
        after = page["pageInfo"]["endCursor"]

    stars = 0
    totals: dict[str, list[Any]] = {}
    for repo in repos:
        owner = repo["owner"]["login"].lower()
        if owner == USERNAME.lower():
            stars += repo.get("stargazerCount", 0)
        if owner not in INCLUDED_OWNERS:
            continue
        edges = (repo.get("languages") or {}).get("edges") or []
        for edge in edges:
            if not edge or not edge.get("node"):
                continue
            name = edge["node"]["name"]
            if name in EXCLUDED_LANGS:
                continue
            color = edge["node"].get("color") or "#8b949e"
            size = edge["size"]
            if name not in totals:
                totals[name] = [color, 0]
            totals[name][1] += size

    ranked_langs = sorted(
        ((name, color, size) for name, (color, size) in totals.items()),
        key=lambda item: item[2],
        reverse=True,
    )[:LANGS_COUNT]

    return {
        "yearly_commits": yearly_commits,
        "lifetime_commits": max(lifetime_commits, yearly_commits),
        "prs": prs,
        "stars": stars,
        "issues": issues_count,
        "active_days": active_days,
        "longest_streak": longest_streak,
        "current_streak": current_streak,
        "monthly_counts": monthly_counts,
        "langs": ranked_langs,
    }


# =============================================================================
# SVG Builders
# =============================================================================
def _short_lang_name(name: str) -> str:
    aliases = {
        "Objective-C": "Obj-C",
        "JavaScript": "JavaScript",
        "Brightscript": "BrightScript",
    }
    name = aliases.get(name, name)
    return name if len(name) <= 12 else name[:11] + "…"


def render_hero(theme_name: str) -> str:
    t = THEMES[theme_name]
    is_dark = theme_name == "dark"
    w, h = 840, 192

    # Cyan-Emerald Matrix falling columns (deterministic, zero JS)
    glyphs = [
        "0", "1", "{", "}", "<", ">", "/", "=", "+", "λ", "Ξ", "Δ",
        "0", "1", "x", "f", "[", "]", ":", ";", "~", "*", "0", "1",
    ]
    col_count = 40
    step_x = w / col_count
    rows = 15
    step_y = 13.0
    matrix_cols: list[str] = []
    for c in range(col_count):
        seed = (c * 73 + 19) % 97
        dur = 3.6 + (seed % 46) / 10.0
        delay = -((seed * 1.37) % dur)
        x = c * step_x + 5.0
        col_op = min(0.95, 0.44 + (seed % 5) * 0.12)
        fsize = 10 + (seed % 3)

        chars: list[str] = []
        for r in range(rows):
            ch = glyphs[(c * 11 + r * 7 + seed) % len(glyphs)]
            y = r * step_y
            fill, op = t["matrix_tail"], 0.54
            if r == rows - 1:
                fill, op = t["matrix_head"], 1.0
            elif r == rows - 2:
                fill, op = t["matrix_bright"], 0.92
            elif r >= rows - 5:
                fill, op = t["matrix_mid"], 0.76
            chars.append(
                f'<text x="{x:.1f}" y="{y:.1f}" fill="{fill}" '
                f'fill-opacity="{op:.2f}" font-size="{fsize}">{esc(ch)}</text>'
            )
        chars_str = "".join(chars)
        delay2 = delay - dur / 2.0
        matrix_cols.append(
            f'<g class="m-col" style="animation-duration:{dur:.2f}s;'
            f'animation-delay:{delay:.2f}s;opacity:{col_op:.2f}">{chars_str}</g>'
            f'<g class="m-col" style="animation-duration:{dur:.2f}s;'
            f'animation-delay:{delay2:.2f}s;opacity:{col_op * 0.78:.2f}">{chars_str}</g>'
        )

    # Pixel Qutzl Quetzal (3 wingbeat frames) + glowing cyan beetle (2 frames)
    q_px = 3.0
    bird_frames_svg = "".join(
        f'<g class="qf-{i}">{sprite_to_rects(frame, q_px, -12 * q_px, -8 * q_px)}</g>'
        for i, frame in enumerate(QUETZAL_FRAMES)
    )
    b_px = 2.3
    bug_frames_svg = (
        '<circle cx="0" cy="0" r="14" fill="#22d3ee" fill-opacity="0.24"/>'
        + "".join(
            f'<g class="bf-{i}">{sprite_to_rects(frame, b_px, -4 * b_px, -3.5 * b_px)}</g>'
            for i, frame in enumerate(BUG_FRAMES)
        )
    )

    if is_dark:
        backdrop = f"""
        <rect width="{w}" height="{h}" fill="#09101a"/>
        <rect width="{w}" height="{h}" fill="url(#uniGlow)"/>
        <circle class="tw-a" cx="520" cy="28" r="1.3" fill="#e8f1fa"/>
        <circle class="tw-b" cx="612" cy="20" r="1.1" fill="#a5f3fc"/>
        <circle class="tw-c" cx="700" cy="34" r="1.4" fill="#e8f1fa"/>
        <circle class="tw-a" cx="784" cy="24" r="1.2" fill="#e8f1fa"/>
        """
        horizon = f"""
        <circle cx="758" cy="162" r="68" fill="url(#sunHalo)"/>
        <circle cx="758" cy="162" r="17" fill="url(#sunDisc)" fill-opacity="0.84"/>
        <path d="M0 185 L136 175 L296 180 L458 158 L562 144 L655 156 L754 140 L840 151 L840 192 L0 192 Z" fill="#18273b" fill-opacity="0.76"/>
        <path d="M0 190 L222 182 L408 170 L544 159 L674 170 L780 157 L840 166 L840 192 L0 192 Z" fill="#0d1624" fill-opacity="0.94"/>
        """
        uni_glow_stops = """
        <stop offset="0%" stop-color="#e8a34a" stop-opacity="0.24"/>
        <stop offset="45%" stop-color="#1c4373" stop-opacity="0.30"/>
        <stop offset="100%" stop-color="#09101a" stop-opacity="0"/>
        """
        scrim_op0, scrim_op1 = "0.88", "0.56"
    else:
        backdrop = f"""
        <rect width="{w}" height="{h}" fill="#eef4fa"/>
        <rect width="{w}" height="{h}" fill="url(#uniGlow)"/>
        """
        horizon = f"""
        <circle cx="758" cy="162" r="62" fill="#ffe3a8" fill-opacity="0.58"/>
        <circle cx="758" cy="162" r="16" fill="#fffaf0" fill-opacity="0.92"/>
        <path d="M0 185 L136 175 L296 180 L458 158 L562 144 L655 156 L754 140 L840 151 L840 192 L0 192 Z" fill="#9fb5cb" fill-opacity="0.58"/>
        <path d="M0 190 L222 182 L408 170 L544 159 L674 170 L780 157 L840 166 L840 192 L0 192 Z" fill="#6f89a4" fill-opacity="0.68"/>
        """
        uni_glow_stops = """
        <stop offset="0%" stop-color="#fbd69a" stop-opacity="0.58"/>
        <stop offset="55%" stop-color="#c9def2" stop-opacity="0.42"/>
        <stop offset="100%" stop-color="#eef4fa" stop-opacity="0"/>
        """
        scrim_op0, scrim_op1 = "0.94", "0.62"

    # 5 crisp focus chips (flush-left, no N badge!)
    chips = [
        ("TS · Go · C#", 94, True),
        ("XCP-ng", 64, False),
        ("Docker", 60, False),
        ("AI Skills", 68, False),
        ("Apps", 50, False),
    ]
    chip_svg: list[str] = []
    cx = 28
    for label, cw, bold in chips:
        txt_col = t["text"] if bold else t["muted"]
        fw = "600" if bold else "500"
        chip_svg.append(
            f'<g transform="translate({cx}, 136)">'
            f'<rect width="{cw}" height="24" rx="6" fill="{t["chip_bg"]}" '
            f'fill-opacity="0.82" stroke="{t["border"]}" stroke-width="1"/>'
            f'<text x="{cw / 2:.1f}" y="15.5" text-anchor="middle" '
            f'font-family="{FONT_SANS}" font-size="11.5" font-weight="{fw}" '
            f'fill="{txt_col}">{esc(label)}</text></g>'
        )
        cx += cw + 7

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" fill="none" role="img" aria-label="Narehood profile header with animated Matrix code rain and Qutzl flight">
  <style>
    @keyframes rainFall {{
      from {{ transform: translateY(-195px); }}
      to   {{ transform: translateY(195px); }}
    }}
    .m-col {{
      font-family: {FONT_MONO};
      font-weight: 600;
      animation-name: rainFall;
      animation-timing-function: linear;
      animation-iteration-count: infinite;
    }}
    @keyframes twinkle {{ 0%, 100% {{ opacity: 0.22; }} 50% {{ opacity: 0.94; }} }}
    .tw-a {{ animation: twinkle 3.2s ease-in-out infinite; }}
    .tw-b {{ animation: twinkle 4.5s ease-in-out infinite 1.1s; }}
    .tw-c {{ animation: twinkle 3.8s ease-in-out infinite 2.2s; }}

    @keyframes flap0 {{ 0%, 24.9% {{ opacity: 1; }} 25%, 100% {{ opacity: 0; }} }}
    @keyframes flap1 {{ 0%, 24.9% {{ opacity: 0; }} 25%, 49.9% {{ opacity: 1; }} 50%, 74.9% {{ opacity: 0; }} 75%, 100% {{ opacity: 1; }} }}
    @keyframes flap2 {{ 0%, 49.9% {{ opacity: 0; }} 50%, 74.9% {{ opacity: 1; }} 75%, 100% {{ opacity: 0; }} }}
    .qf-0 {{ animation: flap0 0.44s steps(1, end) infinite; }}
    .qf-1 {{ animation: flap1 0.44s steps(1, end) infinite; }}
    .qf-2 {{ animation: flap2 0.44s steps(1, end) infinite; }}

    @keyframes qFlight {{
      0%   {{ transform: translate(502px, 78px) rotate(-6deg); }}
      24%  {{ transform: translate(634px, 50px) rotate(4deg); }}
      48%  {{ transform: translate(758px, 80px) rotate(8deg); }}
      50%  {{ transform: translate(760px, 72px) rotate(-4deg); }}
      74%  {{ transform: translate(622px, 100px) rotate(-5deg); }}
      96%  {{ transform: translate(506px, 66px) rotate(5deg); }}
      100% {{ transform: translate(502px, 78px) rotate(-6deg); }}
    }}
    @keyframes qFace {{
      0%, 49.5% {{ transform: scaleX(1); }}
      49.6%, 99.5% {{ transform: scaleX(-1); }}
      100% {{ transform: scaleX(1); }}
    }}
    .q-flight {{ animation: qFlight 11.5s ease-in-out infinite; }}
    .q-face   {{ animation: qFace 11.5s steps(1, end) infinite; }}

    @keyframes bFlight {{
      0%   {{ transform: translate(622px, 62px); opacity: 1; }}
      24%  {{ transform: translate(728px, 76px); opacity: 1; }}
      44%  {{ transform: translate(784px, 68px); opacity: 1; }}
      47%  {{ transform: translate(786px, 70px) scale(0.1); opacity: 0; }}
      54%  {{ transform: translate(536px, 98px) scale(0.2); opacity: 0; }}
      60%  {{ transform: translate(548px, 92px) scale(1); opacity: 1; }}
      80%  {{ transform: translate(516px, 66px); opacity: 1; }}
      95%  {{ transform: translate(586px, 56px); opacity: 1; }}
      100% {{ transform: translate(622px, 62px); opacity: 1; }}
    }}
    @keyframes bugLeg0 {{ 0%, 49.9% {{ opacity: 1; }} 50%, 100% {{ opacity: 0; }} }}
    @keyframes bugLeg1 {{ 0%, 49.9% {{ opacity: 0; }} 50%, 100% {{ opacity: 1; }} }}
    .b-flight {{ animation: bFlight 11.5s ease-in-out infinite; }}
    .bf-0 {{ animation: bugLeg0 0.24s steps(1, end) infinite; }}
    .bf-1 {{ animation: bugLeg1 0.24s steps(1, end) infinite; }}

    @keyframes sparkPop {{
      0%, 44% {{ opacity: 0; transform: scale(0.2); }}
      47% {{ opacity: 1; transform: scale(1.25); }}
      53%, 100% {{ opacity: 0; transform: scale(1.8); }}
    }}
    .spark {{ transform-origin: 784px 68px; animation: sparkPop 11.5s ease-out infinite; }}

    @keyframes livePulse {{
      0%, 100% {{ opacity: 1; }}
      50% {{ opacity: 0.45; }}
    }}
    .pulse {{ animation: livePulse 2.4s ease-in-out infinite; }}
  </style>
  <defs>
    <clipPath id="heroClip"><rect x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" rx="12"/></clipPath>
    <radialGradient id="uniGlow" cx="88%" cy="88%" r="52%">{uni_glow_stops}</radialGradient>
    <radialGradient id="sunHalo" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="#ffb24a" stop-opacity="0.55"/>
      <stop offset="100%" stop-color="#ffb24a" stop-opacity="0"/>
    </radialGradient>
    <linearGradient id="sunDisc" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#ffe6a3"/>
      <stop offset="100%" stop-color="#ff9f2e"/>
    </linearGradient>
    <linearGradient id="matMaskGrad" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="#fff" stop-opacity="1"/>
      <stop offset="56%" stop-color="#fff" stop-opacity="0.88"/>
      <stop offset="100%" stop-color="#fff" stop-opacity="0.42"/>
    </linearGradient>
    <mask id="matMask"><rect width="{w}" height="{h}" fill="url(#matMaskGrad)"/></mask>
    <radialGradient id="scrim" cx="25%" cy="48%" r="44%">
      <stop offset="0%" stop-color="{t['scrim']}" stop-opacity="{scrim_op0}"/>
      <stop offset="58%" stop-color="{t['scrim']}" stop-opacity="{scrim_op1}"/>
      <stop offset="100%" stop-color="{t['scrim']}" stop-opacity="0"/>
    </radialGradient>
  </defs>

  <g clip-path="url(#heroClip)">
    {backdrop}
    <g mask="url(#matMask)">{''.join(matrix_cols)}</g>
    {horizon}
    <g class="spark">
      <circle cx="784" cy="68" r="10" fill="none" stroke="#22d3ee" stroke-width="1.6" stroke-dasharray="3 4"/>
      <circle cx="784" cy="68" r="3.5" fill="#cffafe"/>
    </g>
    <g class="b-flight">{bug_frames_svg}</g>
    <g class="q-flight"><g class="q-face">{bird_frames_svg}</g></g>
    <rect width="{w}" height="{h}" fill="url(#scrim)"/>

    <!-- Foreground Identity (flush-left, clean wordmark without N badge) -->
    <text x="28" y="56" font-family="{FONT_SANS}" font-size="30" font-weight="800" letter-spacing="-0.8" fill="{t['text']}">Narehood</text>
    <text x="28" y="80" font-family="{FONT_SANS}" font-size="13.5" font-weight="400" fill="{t['muted']}">Virtualization · AI Tooling · Self-Hosted Infra · Apps</text>

    <!-- Status Pill -->
    <g transform="translate(28, 96)">
      <rect width="194" height="26" rx="13" fill="{t['green_soft']}" stroke="{t['green_border']}" stroke-width="1"/>
      <circle cx="15" cy="13" r="4" fill="{t['green']}" class="pulse"/>
      <text x="27" y="17" font-family="{FONT_SANS}" font-size="12" font-weight="600" fill="{t['green']}">Shipping xenadmin (Alpha)</text>
    </g>

    <!-- Focus Chips -->
    {''.join(chip_svg)}
  </g>
  <rect x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" rx="12" stroke="{t['border']}" stroke-width="1"/>
</svg>
"""


def render_velocity(theme_name: str, data: dict[str, Any]) -> str:
    t = THEMES[theme_name]
    w, h = 840, 184

    yearly = data["yearly_commits"]
    lifetime = data["lifetime_commits"]
    share = (100.0 * yearly / lifetime) if lifetime else 0.0
    pace = yearly / 365.0

    # Ring gauge math (radius = 40, circumference = 251.33)
    circ = 251.33
    dash_offset = circ * (1.0 - min(1.0, share / 100.0))

    # 3x2 KPI tiles
    kpis = [
        (f"{yearly:,}", "Commits (12m)", t["text"]),
        (f"{lifetime:,}", "Lifetime Commits", t["text"]),
        (f"{data['prs']:,}", "Pull Requests", t["text"]),
        (f"{data['stars']:,}", "Stars Earned", t["text"]),
        (f"{data['issues']:,}", "Issues Filed", t["text"]),
        (f"{pace:.1f} / day", "12m Commit Pace", t["cyan"]),
    ]
    kpi_svg: list[str] = []
    for i, (val, lbl, col) in enumerate(kpis):
        col_idx = i % 3
        row_idx = i // 3
        kx = 148 + col_idx * 138
        ky = 48 + row_idx * 61
        kpi_svg.append(
            f'<g transform="translate({kx}, {ky})">'
            f'<rect width="129" height="53" rx="8" fill="{t["bg"]}" stroke="{t["border_soft"]}" stroke-width="1"/>'
            f'<text x="11" y="25" font-family="{FONT_SANS}" font-size="16.5" font-weight="700" fill="{col}">{esc(val)}</text>'
            f'<text x="11" y="42" font-family="{FONT_SANS}" font-size="10.5" fill="{t["muted"]}">{esc(lbl)}</text>'
            f"</g>"
        )

    # 12-Month Commit Cadence Bars
    monthly = data["monthly_counts"]
    max_m = max(monthly) or 1
    bars_svg: list[str] = []
    for i, cnt in enumerate(monthly):
        bh = max(4.0, (cnt / max_m) * 44.0)
        bx = 12 + i * 19.2
        by = 68.0 - bh
        op = 0.52 + 0.48 * (i / 11.0)
        fill = t["cyan"] if i == 11 else "url(#velBarGrad)"
        bars_svg.append(
            f'<rect x="{bx:.1f}" y="{by:.1f}" width="13.5" height="{bh:.1f}" '
            f'rx="2.5" fill="{fill}" fill-opacity="{op:.2f}"/>'
        )

    streak_label = (
        f"{data['current_streak']}d now · {data['longest_streak']}d best"
        if data["current_streak"] > 0
        else f"{data['longest_streak']}d best"
    )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" fill="none" role="img" aria-label="Engineering Velocity telemetry">
  <defs>
    <linearGradient id="velRing" x1="0" y1="0" x2="100" y2="100" gradientUnits="userSpaceOnUse">
      <stop offset="0%" stop-color="#39c5cf"/>
      <stop offset="55%" stop-color="#58a6ff"/>
      <stop offset="100%" stop-color="#a371f7"/>
    </linearGradient>
    <linearGradient id="velBarGrad" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#39c5cf"/>
      <stop offset="100%" stop-color="#3178c6"/>
    </linearGradient>
  </defs>

  <rect x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" rx="12" fill="{t['surface']}" stroke="{t['border']}" stroke-width="1"/>

  <!-- Card Header -->
  <text x="20" y="29" font-family="{FONT_MONO}" font-size="11" font-weight="700" letter-spacing="0.8" fill="{t['muted']}">ENGINEERING VELOCITY · LIVE GRAPHQL TELEMETRY</text>
  <g transform="translate(652, 14)">
    <rect width="168" height="21" rx="5" fill="{t['cyan_soft']}"/>
    <text x="84" y="14" text-anchor="middle" font-family="{FONT_MONO}" font-size="9.5" font-weight="700" letter-spacing="0.5" fill="{t['cyan']}">PRIVATE-AWARE · DAILY</text>
  </g>

  <!-- Left Velocity Ring -->
  <g transform="translate(26, 54)">
    <circle cx="52" cy="52" r="40" stroke="{t['border']}" stroke-width="7.5"/>
    <circle cx="52" cy="52" r="40" stroke="url(#velRing)" stroke-width="7.5" stroke-linecap="round"
            stroke-dasharray="{circ:.2f}" stroke-dashoffset="{dash_offset:.2f}" transform="rotate(-90 52 52)"/>
    <text x="52" y="50" text-anchor="middle" font-family="{FONT_MONO}" font-size="17" font-weight="800" fill="{t['text']}">{share:.1f}%</text>
    <text x="52" y="65" text-anchor="middle" font-family="{FONT_MONO}" font-size="8.5" fill="{t['muted']}">12M SHARE</text>
  </g>

  <!-- Middle 3x2 KPIs -->
  {''.join(kpi_svg)}

  <!-- Right 12-Month Commit Cadence Panel -->
  <g transform="translate(566, 48)">
    <rect width="254" height="114" rx="9" fill="{t['bg']}" stroke="{t['border_soft']}" stroke-width="1"/>
    <text x="12" y="18" font-family="{FONT_MONO}" font-size="9.5" font-weight="700" letter-spacing="0.5" fill="{t['muted']}">12M COMMIT CADENCE</text>
    <text x="242" y="18" text-anchor="end" font-family="{FONT_MONO}" font-size="9.5" font-weight="700" fill="{t['green']}">● {data['active_days']}d ACTIVE</text>
    <line x1="12" y1="69" x2="242" y2="69" stroke="{t['border_soft']}" stroke-width="1"/>
    {''.join(bars_svg)}
    <text x="12" y="82" font-family="{FONT_MONO}" font-size="8.5" fill="{t['subtle']}">12m ago</text>
    <text x="242" y="82" text-anchor="end" font-family="{FONT_MONO}" font-size="8.5" fill="{t['subtle']}">Now</text>
    <line x1="12" y1="90" x2="242" y2="90" stroke="{t['border_soft']}" stroke-width="1"/>
    <text x="12" y="105" font-family="{FONT_MONO}" font-size="9.5" fill="{t['muted']}">Streak: <tspan fill="{t['text']}" font-weight="700">{esc(streak_label)}</tspan></text>
  </g>
</svg>
"""


def render_runtime(theme_name: str, langs: list[tuple[str, str, int]]) -> str:
    t = THEMES[theme_name]
    w, h = 840, 226
    total = sum(size for _, _, size in langs) or 1

    # Full-width 20-segment spectrum bar (width = 800)
    bar_w = 800.0
    seg_svg: list[str] = []
    sx = 0.0
    for _, color, size in langs:
        sw = max(2.5, bar_w * (size / total))
        seg_svg.append(
            f'<rect x="{sx:.2f}" y="0" width="{sw:.2f}" height="8" fill="{color}"/>'
        )
        sx += sw

    # Top 5 visual mini-bar cards across 5 columns
    top5 = langs[:5]
    max_top = top5[0][2] if top5 else 1
    top_svg: list[str] = []
    for i, (name, color, size) in enumerate(top5):
        pct = 100.0 * size / total
        tx = 20 + i * 162
        fill_w = max(12.0, 134.0 * (size / max_top))
        top_svg.append(
            f'<g transform="translate({tx}, 64)">'
            f'<rect width="152" height="44" rx="8" fill="{t["bg"]}" stroke="{t["border_soft"]}" stroke-width="1"/>'
            f'<circle cx="14" cy="17" r="4" fill="{color}"/>'
            f'<text x="24" y="21" font-family="{FONT_SANS}" font-size="12" font-weight="600" fill="{t["text"]}">{esc(_short_lang_name(name))}</text>'
            f'<text x="142" y="21" text-anchor="end" font-family="{FONT_MONO}" font-size="10.5" font-weight="600" fill="{t["muted"]}">{pct:.1f}%</text>'
            f'<rect x="10" y="31" width="132" height="5" rx="2.5" fill="{t["surface"]}"/>'
            f'<rect x="10" y="31" width="{fill_w:.1f}" height="5" rx="2.5" fill="{color}"/>'
            f"</g>"
        )

    # Remaining 15 languages in aligned 5x3 pill grid
    tail_svg: list[str] = []
    for i, (name, color, size) in enumerate(langs[5:20]):
        col = i % 5
        row = i // 5
        tx = 20 + col * 162
        ty = 128 + row * 29
        pct = 100.0 * size / total
        tail_svg.append(
            f'<g transform="translate({tx}, {ty})">'
            f'<rect width="152" height="23" rx="6" fill="{t["bg"]}" stroke="{t["border_soft"]}" stroke-width="1"/>'
            f'<circle cx="12" cy="11.5" r="3.4" fill="{color}"/>'
            f'<text x="21" y="15" font-family="{FONT_SANS}" font-size="10.8" font-weight="500" fill="{t["text"]}">{esc(_short_lang_name(name))}</text>'
            f'<text x="144" y="15" text-anchor="end" font-family="{FONT_MONO}" font-size="9.5" fill="{t["muted"]}">{pct:.2f}%</text>'
            f"</g>"
        )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" fill="none" role="img" aria-label="Runtime Stack across all 20 languages">
  <defs>
    <clipPath id="barClip"><rect x="0" y="0" width="{bar_w:.0f}" height="8" rx="4"/></clipPath>
  </defs>

  <rect x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" rx="12" fill="{t['surface']}" stroke="{t['border']}" stroke-width="1"/>

  <text x="20" y="29" font-family="{FONT_MONO}" font-size="11" font-weight="700" letter-spacing="0.8" fill="{t['muted']}">RUNTIME STACK · ALL {len(langs)} LANGUAGES</text>
  <g transform="translate(668, 14)">
    <rect width="152" height="21" rx="5" fill="{t['accent_soft']}"/>
    <text x="76" y="14" text-anchor="middle" font-family="{FONT_MONO}" font-size="9.5" font-weight="700" letter-spacing="0.5" fill="{t['accent']}">PRIVATE REPOS + FORKS</text>
  </g>

  <g transform="translate(20, 44)" clip-path="url(#barClip)">
    <rect width="{bar_w:.0f}" height="8" fill="{t['bg']}"/>
    {''.join(seg_svg)}
  </g>

  {''.join(top_svg)}
  <line x1="20" y1="118" x2="820" y2="118" stroke="{t['border_soft']}" stroke-width="1" stroke-dasharray="3 3"/>
  {''.join(tail_svg)}
</svg>
"""


def render_section_header(theme_name: str, left: str, right: str) -> str:
    t = THEMES[theme_name]
    w, h = 840, 24
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" fill="none" role="img" aria-label="{esc(left)}">
  <text x="2" y="16" font-family="{FONT_MONO}" font-size="11" font-weight="700" letter-spacing="0.8" fill="{t['muted']}">{esc(left)}</text>
  <text x="{w - 2}" y="16" text-anchor="end" font-family="{FONT_MONO}" font-size="10.5" fill="{t['subtle']}">{esc(right)}</text>
</svg>
"""


def render_repo_card(theme_name: str, repo: dict[str, Any]) -> str:
    t = THEMES[theme_name]
    w, h = 414, 108
    tone = repo["badge_tone"]
    badge_bg = t[f"{tone}_soft"]
    badge_fg = t[tone]
    bw = max(52, len(repo["badge"]) * 7 + 16)

    lines_svg = "".join(
        f'<text x="16" y="{54 + i * 16}" font-family="{FONT_SANS}" font-size="12" fill="{t["muted"]}">{esc(line)}</text>'
        for i, line in enumerate(repo["lines"])
    )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" fill="none" role="img" aria-label="{esc(repo['name'])}">
  <rect x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" rx="10" fill="{t['surface']}" stroke="{t['border']}" stroke-width="1"/>
  <text x="16" y="29" font-family="{FONT_SANS}" font-size="14.5" font-weight="600" fill="{t['accent']}">{esc(repo['name'])} ↗</text>
  <g transform="translate({w - bw - 14}, 14)">
    <rect width="{bw}" height="20" rx="5" fill="{badge_bg}"/>
    <text x="{bw / 2:.1f}" y="13.5" text-anchor="middle" font-family="{FONT_MONO}" font-size="9.5" font-weight="700" letter-spacing="0.4" fill="{badge_fg}">{esc(repo['badge'])}</text>
  </g>
  {lines_svg}
  <circle cx="20" cy="91" r="4" fill="{repo['lang_color']}"/>
  <text x="30" y="95" font-family="{FONT_SANS}" font-size="11" fill="{t['subtle']}">{esc(repo['lang'])}</text>
  <text x="{w - 16}" y="95" text-anchor="end" font-family="{FONT_MONO}" font-size="10.5" fill="{t['subtle']}">{esc(repo['category'])}</text>
</svg>
"""


def render_mini_repo_card(theme_name: str, repo: dict[str, Any]) -> str:
    t = THEMES[theme_name]
    w, h = 414, 42
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" fill="none" role="img" aria-label="{esc(repo['name'])}">
  <rect x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" rx="8" fill="{t['surface']}" stroke="{t['border']}" stroke-width="1"/>
  <text x="15" y="25" font-family="{FONT_SANS}" font-size="12.5" font-weight="600" fill="{t['accent']}">{esc(repo['name'])} ↗</text>
  <text x="{w - 15}" y="25" text-anchor="end" font-family="{FONT_SANS}" font-size="11.5" fill="{t['muted']}">{esc(repo['desc'])}</text>
</svg>
"""


def render_private_builds(theme_name: str) -> str:
    t = THEMES[theme_name]
    w, h = 840, 232
    cards_svg: list[str] = []
    for i, item in enumerate(PRIVATE_ORG_BUILDS):
        col = i % 3
        row = i // 3
        cx = col * 284
        cy = 32 + row * 104
        cw, ch = 272, 94
        tone = item["tone"]
        badge_bg = t[f"{tone}_soft"]
        badge_fg = t[tone]
        bw = max(46, len(item["badge"]) * 6.4 + 14)

        lines = "".join(
            f'<text x="13" y="{47 + j * 15}" font-family="{FONT_SANS}" font-size="11.2" fill="{t["muted"]}">{esc(line)}</text>'
            for j, line in enumerate(item["lines"])
        )

        cards_svg.append(
            f'<g transform="translate({cx}, {cy})">'
            f'<rect x="0.5" y="0.5" width="{cw - 1}" height="{ch - 1}" rx="10" fill="{t["surface"]}" stroke="{t["border"]}" stroke-width="1"/>'
            f'<text x="13" y="25" font-family="{FONT_SANS}" font-size="13.5" font-weight="600" fill="{t["text"]}">{esc(item["name"])}</text>'
            f'<g transform="translate({cw - bw - 12:.1f}, 11)">'
            f'<rect width="{bw:.1f}" height="18" rx="5" fill="{badge_bg}"/>'
            f'<text x="{bw / 2:.1f}" y="12" text-anchor="middle" font-family="{FONT_MONO}" font-size="8.8" font-weight="700" letter-spacing="0.3" fill="{badge_fg}">{esc(item["badge"])}</text>'
            f"</g>"
            f"{lines}"
            f'<text x="13" y="83" font-family="{FONT_MONO}" font-size="9" fill="{t["subtle"]}">PRIVATE ORG</text>'
            f'<text x="{cw - 13}" y="83" text-anchor="end" font-family="{FONT_MONO}" font-size="9" fill="{t["subtle"]}">LOCKED</text>'
            f"</g>"
        )

    # Lock icon path (GitHub Octicon 16x16 scaled to 12x12)
    lock_icon = (
        f'<g transform="translate(2, 6) scale(0.75)" fill="{t["muted"]}">'
        '<path d="M4 4a4 4 0 0 1 8 0v2h.25c.966 0 1.75.784 1.75 1.75v5.5A1.75 1.75 0 0 1 12.25 15h-8.5A1.75 1.75 0 0 1 2 13.25v-5.5C2 6.784 2.784 6 3.75 6H4Zm8.25 3.5h-8.5a.25.25 0 0 0-.25.25v5.5c0 .138.112.25.25.25h8.5a.25.25 0 0 0 .25-.25v-5.5a.25.25 0 0 0-.25-.25ZM10.5 6V4a2.5 2.5 0 1 0-5 0v2Z"/>'
        "</g>"
    )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" fill="none" role="img" aria-label="Private and organization builds">
  {lock_icon}
  <text x="20" y="16" font-family="{FONT_MONO}" font-size="11" font-weight="700" letter-spacing="0.8" fill="{t['muted']}">PRIVATE &amp; ORG BUILDS</text>
  <text x="{w - 2}" y="16" text-anchor="end" font-family="{FONT_MONO}" font-size="10.5" fill="{t['subtle']}">Unlinked · No repo URLs</text>
  {''.join(cards_svg)}
</svg>
"""


def write_svg(path: Path, content: str) -> None:
    clean = content.strip() + "\n"
    # Validate strict XML well-formedness before writing
    ET.fromstring(clean.encode("utf-8"))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(clean, encoding="utf-8", newline="\n")


def main() -> None:
    data = fetch_profile_data()
    print(
        f"Fetched: yearly={data['yearly_commits']} lifetime={data['lifetime_commits']} "
        f"prs={data['prs']} stars={data['stars']} issues={data['issues']} "
        f"active_days={data['active_days']} streak={data['current_streak']}/{data['longest_streak']} "
        f"langs={len(data['langs'])}"
    )

    for theme_name in ("dark", "light"):
        write_svg(OUT_DIR / f"hero-{theme_name}.svg", render_hero(theme_name))
        write_svg(
            OUT_DIR / f"velocity-{theme_name}.svg", render_velocity(theme_name, data)
        )
        write_svg(
            OUT_DIR / f"runtime-{theme_name}.svg",
            render_runtime(theme_name, data["langs"]),
        )
        write_svg(
            OUT_DIR / f"header-public-{theme_name}.svg",
            render_section_header(
                theme_name, "PUBLIC REPOSITORIES", "Clickable repo cards ↗"
            ),
        )
        write_svg(
            OUT_DIR / f"header-activity-{theme_name}.svg",
            render_section_header(
                theme_name, "CONTRIBUTION PIPELINE · PACMAN GRAPH", "CRON 0 */12 * * *"
            ),
        )
        for repo in PUBLIC_REPOS:
            write_svg(
                OUT_DIR / f"repo-{repo['slug']}-{theme_name}.svg",
                render_repo_card(theme_name, repo),
            )
        for repo in PUBLIC_MINI_REPOS:
            write_svg(
                OUT_DIR / f"repo-{repo['slug']}-{theme_name}.svg",
                render_mini_repo_card(theme_name, repo),
            )
        write_svg(
            OUT_DIR / f"private-builds-{theme_name}.svg",
            render_private_builds(theme_name),
        )

    print(f"Generated all dark/light SVGs in {OUT_DIR}/")


if __name__ == "__main__":
    main()
