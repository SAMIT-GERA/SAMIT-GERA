"""Animate GitHub's public contribution grid into a city, preserving each daily level."""

import argparse
from dataclasses import dataclass
from datetime import date, timedelta
from html.parser import HTMLParser
from pathlib import Path
import re
from urllib.request import Request, urlopen


@dataclass(frozen=True)
class Day:
    count: int
    level: int


class CalendarParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.cells = {}
        self.labels = {}
        self.current_label = None

    def handle_starttag(self, tag, attributes):
        attrs = dict(attributes)
        if tag == "td" and attrs.get("data-date") and attrs.get("id"):
            self.cells[attrs["id"]] = date.fromisoformat(attrs["data-date"]), int(attrs["data-level"])
        if tag == "tool-tip" and attrs.get("for", "").startswith("contribution-day-component-"):
            self.current_label = attrs["for"]

    def handle_data(self, data):
        if self.current_label:
            self.labels[self.current_label] = self.labels.get(self.current_label, "") + data

    def handle_endtag(self, tag):
        if tag == "tool-tip":
            self.current_label = None


def calendar_days(html):
    parser = CalendarParser()
    parser.feed(html)
    days = {}
    for cell_id, (day, level) in parser.cells.items():
        label = parser.labels.get(cell_id, "").strip()
        match = re.match(r"(No|[\d,]+) contributions? on\b", label)
        if not match or not 0 <= level <= 4:
            raise ValueError(f"Invalid GitHub calendar cell for {day}")
        count = 0 if match[1] == "No" else int(match[1].replace(",", ""))
        if bool(count) != bool(level):
            raise ValueError(f"Inconsistent GitHub calendar cell for {day}")
        days[day] = Day(count, level)

    ordered = sorted(days)
    if not 360 <= len(ordered) <= 371 or (ordered[-1] - ordered[0]).days != len(ordered) - 1:
        raise ValueError("GitHub did not return a complete contribution calendar")
    return days


COLORS = (
    ("#161b22", "#11161d", "#0f141a"),
    ("#0e4429", "#0b3923", "#082d1b"),
    ("#006d32", "#005729", "#004321"),
    ("#26a641", "#18762e", "#115925"),
    ("#39d353", "#22933c", "#19672c"),
)
HEIGHTS = (3, 17, 33, 51, 70)


def cell_svg(day, activity, week, row, spacing):
    level = activity.level
    height = HEIGHTS[level]
    top, front, side = COLORS[level]
    grid_x = 69 + spacing * week
    grid_y = 96 + spacing * row
    city_x = 110 + spacing * .95 * week - 11.5 * row
    city_y = 168 + .38 * week + 7.6 * row - height
    word = "contribution" if activity.count == 1 else "contributions"
    return (
        f'<g class="cell" data-date="{day}" data-count="{activity.count}" data-level="{level}" '
        f'style="--gx:{grid_x:.2f}px;--gy:{grid_y:.2f}px;--cx:{city_x:.2f}px;--cy:{city_y:.2f}px">'
        f'<title>{day:%d %b %Y}: {activity.count} {word}</title>'
        f'<g class="walls">'
        f'<path d="M-5.5 6L5.5 7.1v{height}l-11 -1.1Z" fill="{front}"/>'
        f'<path d="M5.5 7.1L11 1.1v{height}l-5.5 6Z" fill="{side}"/>'
        f'</g><rect class="roof" width="11" height="11" fill="{top}" stroke="#f0f6fc" stroke-opacity=".09" stroke-width=".55"/>'
        f'</g>'
    )


def contribution_svg(days):
    first, last = min(days), max(days)
    sunday = first - timedelta(days=(first.weekday() + 1) % 7)
    columns = 1 + (last - sunday).days // 7
    spacing = 753 / columns
    total = sum(activity.count for activity in days.values())
    positions = []
    month_labels = []
    previous_label = 22

    for day, activity in sorted(days.items()):
        week, row = divmod((day - sunday).days, 7)
        positions.append((row, week, day, activity))
        if day.day == 1:
            x = 69 + spacing * week
            if x - previous_label >= 33 and x < 819:
                month_labels.append(f'<text x="{x:.2f}" y="85">{day:%b}</text>')
                previous_label = x

    # Paint toward the foreground, so nearer buildings correctly occlude farther roofs.
    tiles = "".join(cell_svg(day, activity, week, row, spacing)
                    for row, week, day, activity in sorted(positions))
    legend = "".join(
        f'<rect x="{751 + index * 14}" y="253" width="11" height="11" rx="2" fill="{palette[0]}" stroke="#f0f6fc" stroke-opacity=".09"/>'
        for index, palette in enumerate(COLORS)
    )

    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 285" width="900" height="285" role="img" aria-labelledby="title desc">
  <title id="title">GitHub contribution calendar transforming into a city</title>
  <desc id="desc">{total:,} GitHub contributions from {first:%d %b %Y} to {last:%d %b %Y}. Every date stays in the same week and day-of-week position as the green squares rise. Dark squares remain low and brighter green levels make taller towers.</desc>
  <style>
    text {{ font-family: system-ui, sans-serif; }}
    .label {{ fill: #9198a1; font-size: 12px; }}
    .cell {{ transform: translate(var(--gx), var(--gy)); animation: rise 8s ease-in-out infinite; }}
    .roof {{ rx: 2px; animation: tilt 8s ease-in-out infinite; }}
    .walls {{ opacity: 0; animation: unfold 8s ease-in-out infinite; }}
    .weekdays {{ animation: weekdays 8s ease-in-out infinite; }}
    @keyframes rise {{
      0%, 20%, 92%, 100% {{ transform: translate(var(--gx), var(--gy)); }}
      45%, 68% {{ transform: translate(var(--cx), var(--cy)); }}
    }}
    @keyframes tilt {{
      0%, 20%, 92%, 100% {{ transform: matrix(1, 0, 0, 1, 0, 0); rx: 2px; }}
      45%, 68% {{ transform: matrix(1, .1, -.5, .5454545, 0, 0); rx: 0; }}
    }}
    @keyframes unfold {{
      0%, 24%, 87%, 100% {{ opacity: 0; transform: scaleY(0); }}
      45%, 68% {{ opacity: 1; transform: scaleY(1); }}
    }}
    @keyframes weekdays {{
      0%, 23%, 87%, 100% {{ opacity: 1; }}
      41%, 74% {{ opacity: 0; }}
    }}
    @media (prefers-reduced-motion: reduce) {{
      .cell, .roof, .walls, .weekdays {{ animation: none; }}
    }}
  </style>
  <rect x=".5" y=".5" width="899" height="284" rx="8" fill="#0d1117" stroke="#30363d"/>
  <text x="26" y="34" fill="#f0f6fc" font-size="19" font-weight="600">{total:,} contributions</text>
  <text x="874" y="34" class="label" text-anchor="end">{first:%d %b %Y} – {last:%d %b %Y}</text>
  <path d="M26 51H874" stroke="#21262d"/>
  <g class="label">{''.join(month_labels)}</g>
  <g class="label weekdays">
    <text x="26" y="{105 + spacing:.2f}">Mon</text>
    <text x="26" y="{105 + 3 * spacing:.2f}">Wed</text>
    <text x="26" y="{105 + 5 * spacing:.2f}">Fri</text>
  </g>
  <g>{tiles}</g>
  <text x="26" y="262" class="label">Contribution activity</text>
  <g class="label">
    <text x="740" y="263" text-anchor="end">Less</text>
    {legend}
    <text x="832" y="263">More</text>
  </g>
</svg>
'''


def main():
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("--user", default="SAMIT-GERA")
    args.add_argument("--output", type=Path, default=Path("assets/contribution-city.svg"))
    args.add_argument("--calendar", type=Path, help="Read a saved GitHub calendar for local verification")
    options = args.parse_args()
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9-]{0,38}", options.user):
        args.error("Invalid GitHub login")
    if options.calendar:
        html = options.calendar.read_text(encoding="utf-8")
    else:
        request = Request(
            f"https://github.com/users/{options.user}/contributions",
            headers={
                "Accept-Language": "en-US",
                "Cache-Control": "no-cache",
                "User-Agent": "GitHub-profile-contribution-city",
            },
        )
        with urlopen(request, timeout=30) as response:
            html = response.read().decode("utf-8")
    days = calendar_days(html)
    svg = contribution_svg(days)
    options.output.parent.mkdir(parents=True, exist_ok=True)
    if not options.output.exists() or options.output.read_text(encoding="utf-8") != svg:
        options.output.write_text(svg, encoding="utf-8")
    print(f"{options.user}: {sum(day.count for day in days.values()):,} visible contributions through {max(days)}")


if __name__ == "__main__":
    main()
