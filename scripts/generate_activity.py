#!/usr/bin/env python3
"""Generate a Nixie-tube machined steel GitHub contribution matrix SVG from real GraphQL data."""

from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.request
from pathlib import Path
from xml.sax.saxutils import escape

QUERY = """
query($login: String!) {
  user(login: $login) {
    contributionsCollection {
      contributionCalendar {
        totalContributions
        months {
          name
          year
          firstDay
          totalWeeks
        }
        weeks {
          firstDay
          contributionDays {
            date
            contributionCount
            contributionLevel
            weekday
          }
        }
      }
    }
  }
}
"""

LEVEL_STYLES = {
    "NONE": ("#14171d", "#20252e", False),
    "FIRST_QUARTILE": ("#6b3109", "#9e4910", False),
    "SECOND_QUARTILE": ("#b8540b", "#e06d14", False),
    "THIRD_QUARTILE": ("#f07c12", "#ff9e2c", True),
    "FOURTH_QUARTILE": ("#ffb038", "#ffe2a3", True),
}


def fetch_calendar(username: str, token: str) -> dict:
    payload = json.dumps({"query": QUERY, "variables": {"login": username}}).encode("utf-8")
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=payload,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": "nixie-profile-activity-generator",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    if "errors" in data:
        raise RuntimeError(f"GitHub GraphQL error: {data['errors']}")
    return data["data"]["user"]["contributionsCollection"]["contributionCalendar"]


def render_svg(calendar: dict, username: str) -> str:
    total = int(calendar["totalContributions"])
    weeks = calendar["weeks"]
    months = calendar["months"]

    # Grid geometry inside 900x214 outer steel chassis (inner glass cavity x=24..876, y=50..192)
    cell = 11.4
    pitch = 14.6
    grid_x = 78.0
    grid_y = 78.0

    # Month labels aligned to week indices; skip edge labels that would crowd neighbors
    month_svg = []
    week_idx = 0
    last_label_x = -100.0
    for m in months:
        span = int(m["totalWeeks"])
        if span >= 2:
            mx = grid_x + week_idx * pitch
            if mx - last_label_x >= 36.0 and mx <= 840.0:
                month_svg.append(
                    f'    <text x="{mx:.1f}" y="68" '
                    f'font-family="ui-monospace,\'Cascadia Mono\',\'SFMono-Regular\',Menlo,Consolas,monospace" '
                    f'font-size="10.5" fill="#a8aeb8">{escape(m["name"])}</text>'
                )
                last_label_x = mx
        week_idx += span

    # Weekday labels (Mon=1, Wed=3, Fri=5)
    weekday_svg = []
    for row, label in ((1, "Mon"), (3, "Wed"), (5, "Fri")):
        wy = grid_y + row * pitch + 9.2
        weekday_svg.append(
            f'    <text x="40" y="{wy:.1f}" '
            f'font-family="ui-monospace,\'Cascadia Mono\',\'SFMono-Regular\',Menlo,Consolas,monospace" '
            f'font-size="10.5" fill="#9ea5b0">{label}</text>'
        )

    # Contribution cathode sockets
    cells_unlit = []
    cells_lit = []
    for w_i, week in enumerate(weeks):
        cx = grid_x + w_i * pitch
        for day in week["contributionDays"]:
            row = int(day["weekday"])
            cy = grid_y + row * pitch
            level = day.get("contributionLevel", "NONE")
            count = int(day.get("contributionCount", 0))
            date_str = escape(day.get("date", ""))
            fill, stroke, glow = LEVEL_STYLES.get(level, LEVEL_STYLES["NONE"])
            title = f"{count} contributions on {date_str}" if count != 1 else f"1 contribution on {date_str}"
            rect = (
                f'      <rect x="{cx:.1f}" y="{cy:.1f}" width="{cell:.1f}" height="{cell:.1f}" '
                f'rx="2" fill="{fill}" stroke="{stroke}" stroke-width="0.75">'
                f"<title>{title}</title></rect>"
            )
            if glow:
                cells_lit.append(rect)
            else:
                cells_unlit.append(rect)

    # Legend swatches on top right
    legend_levels = ["NONE", "FIRST_QUARTILE", "SECOND_QUARTILE", "THIRD_QUARTILE", "FOURTH_QUARTILE"]
    legend_rects = []
    for idx, lvl in enumerate(legend_levels):
        fill, stroke, _ = LEVEL_STYLES[lvl]
        lx = 746.0 + idx * 16.0
        legend_rects.append(
            f'  <rect x="{lx:.1f}" y="22.5" width="11" height="11" rx="2" '
            f'fill="{fill}" stroke="{stroke}" stroke-width="0.75"/>'
        )

    unit = "contribution" if total == 1 else "contributions"
    aria = f"{username} GitHub activity matrix: {total} {unit} in the last year"

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="900" height="214" viewBox="0 0 900 214" role="img" aria-label="{escape(aria)}">
  <defs>
    <linearGradient id="rack-bg" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="#1c1f25"/>
      <stop offset="1" stop-color="#121419"/>
    </linearGradient>
    <pattern id="brushed" width="8" height="4" patternUnits="userSpaceOnUse">
      <rect width="8" height="1" y="0" fill="#ffffff" fill-opacity="0.018"/>
      <rect width="8" height="1" y="2" fill="#000000" fill-opacity="0.06"/>
    </pattern>
    <radialGradient id="rust-tl" cx="0.03" cy="0.06" r="0.22">
      <stop offset="0" stop-color="#873310" stop-opacity="0.46"/>
      <stop offset="0.48" stop-color="#531e09" stop-opacity="0.22"/>
      <stop offset="1" stop-color="#3a1406" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="rust-br" cx="0.97" cy="0.94" r="0.24">
      <stop offset="0" stop-color="#82300f" stop-opacity="0.48"/>
      <stop offset="0.48" stop-color="#501c08" stop-opacity="0.22"/>
      <stop offset="1" stop-color="#3a1406" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="rust-rim" cx="0.38" cy="1.0" r="0.30">
      <stop offset="0" stop-color="#762b0d" stop-opacity="0.40"/>
      <stop offset="0.55" stop-color="#481907" stop-opacity="0.15"/>
      <stop offset="1" stop-color="#3a1406" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="bolt-rust" cx="0.46" cy="0.44" r="0.52">
      <stop offset="0.2" stop-color="#943912" stop-opacity="0.58"/>
      <stop offset="0.58" stop-color="#581f09" stop-opacity="0.28"/>
      <stop offset="1" stop-color="#3a1406" stop-opacity="0"/>
    </radialGradient>
    <filter id="rust-texture" x="-5%" y="-5%" width="110%" height="110%">
      <feTurbulence type="fractalNoise" baseFrequency="0.11" numOctaves="4" seed="67" result="noise"/>
      <feDisplacementMap in="SourceGraphic" in2="noise" scale="10" xChannelSelector="R" yChannelSelector="G" result="disp"/>
      <feColorMatrix in="noise" type="matrix" values="0 0 0 0 0.55  0 0 0 0 0.20  0 0 0 0 0.06  0 0 0 0.38 0" result="oxide"/>
      <feComposite in="oxide" in2="disp" operator="in" result="grain"/>
      <feMerge>
        <feMergeNode in="disp"/>
        <feMergeNode in="grain"/>
      </feMerge>
    </filter>
    <clipPath id="plate-rust-clip">
      <rect x="1" y="1" width="898" height="212" rx="5.5"/>
    </clipPath>
    <filter id="cell-glow" x="-40%" y="-40%" width="180%" height="180%">
      <feGaussianBlur stdDeviation="2.2" result="blur"/>
      <feMerge>
        <feMergeNode in="blur"/>
        <feMergeNode in="SourceGraphic"/>
      </feMerge>
    </filter>
    <g id="screw">
      <circle cx="0.7" cy="1.1" r="8.2" fill="url(#bolt-rust)"/>
      <circle cx="0" cy="0" r="3.6" fill="#0b0c0f" stroke="#2d3139" stroke-width="0.9"/>
      <circle cx="0" cy="0" r="2.2" fill="#252930" stroke="#474d56" stroke-width="0.6"/>
      <line x1="-1.5" y1="-1" x2="1.5" y2="1" stroke="#0d0e11" stroke-width="0.8"/>
    </g>
  </defs>

  <!-- Outer blackened-steel plate -->
  <rect x="0.75" y="0.75" width="898.5" height="212.5" rx="6" fill="url(#rack-bg)" stroke="#333840" stroke-width="1.3"/>
  <rect x="1.5" y="1.5" width="897" height="211" rx="5.5" fill="url(#brushed)"/>
  <g clip-path="url(#plate-rust-clip)" filter="url(#rust-texture)">
    <rect width="900" height="214" fill="url(#rust-tl)"/>
    <rect width="900" height="214" fill="url(#rust-br)"/>
    <rect width="900" height="214" fill="url(#rust-rim)"/>
  </g>
  <line x1="12" y1="2.2" x2="888" y2="2.2" stroke="#3a3f48" stroke-opacity="0.45" stroke-width="1"/>

  <use href="#screw" x="13" y="13"/>
  <use href="#screw" x="887" y="13"/>
  <use href="#screw" x="13" y="201"/>
  <use href="#screw" x="887" y="201"/>

  <!-- Top telemetry header (real GitHub count) -->
  <text x="28" y="32"
        font-family="ui-monospace,'Cascadia Mono','SFMono-Regular',Menlo,Consolas,monospace"
        font-size="13" font-weight="700" fill="#ff981a">{total}</text>
  <text x="{36 + len(str(total)) * 8.5:.1f}" y="32"
        font-family="system-ui,-apple-system,'Segoe UI',Helvetica,Arial,sans-serif"
        font-size="13" font-weight="500" fill="#c7cdd6">{unit} in the last year</text>

  <!-- Plasma intensity scale -->
  <text x="738" y="31.5" text-anchor="end"
        font-family="ui-monospace,'Cascadia Mono','SFMono-Regular',Menlo,Consolas,monospace"
        font-size="10.5" fill="#9ea5b0">Less</text>
{chr(10).join(legend_rects)}
  <text x="832" y="31.5"
        font-family="ui-monospace,'Cascadia Mono','SFMono-Regular',Menlo,Consolas,monospace"
        font-size="10.5" fill="#9ea5b0">More</text>

  <!-- Recessed dark cavity for contribution grid -->
  <rect x="24" y="48" width="852" height="146" rx="5" fill="#08090b" stroke="#2d323b" stroke-width="1.1"/>

  <!-- Month & weekday labels -->
  <g>
{chr(10).join(month_svg)}
{chr(10).join(weekday_svg)}
  </g>

  <!-- Unlit & low-level cathode sockets -->
  <g>
{chr(10).join(cells_unlit)}
  </g>

  <!-- High-intensity lit Nixie plasma cells -->
  <g filter="url(#cell-glow)">
{chr(10).join(cells_lit)}
  </g>
</svg>
"""


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate Nixie-themed GitHub contribution SVG.")
    parser.add_argument("--username", default=os.environ.get("GITHUB_USERNAME", "AmriMahfudz-05"))
    parser.add_argument("--input", help="Optional path to pre-fetched GraphQL JSON response.")
    parser.add_argument("--output", default="assets/activity.svg")
    args = parser.parse_args()

    if args.input:
        raw = json.loads(Path(args.input).read_text(encoding="utf-8"))
        calendar = raw["data"]["user"]["contributionsCollection"]["contributionCalendar"]
    else:
        token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
        if not token:
            print("Error: GITHUB_TOKEN or --input is required.", file=sys.stderr)
            return 1
        calendar = fetch_calendar(args.username, token)

    svg = render_svg(calendar, args.username)
    out_path = Path(args.output)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(svg, encoding="utf-8")
    print(f"Wrote {out_path} ({calendar['totalContributions']} contributions)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
