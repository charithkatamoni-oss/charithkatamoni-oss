"""Read the public GitHub calendar without a personal token. Python 3.11+."""

from __future__ import annotations

import calendar
import datetime as dt
import json
import re
import time
from collections import Counter
from html.parser import HTMLParser
from urllib.error import URLError
from urllib.request import Request, urlopen

from profile_art import CYAN, EDGE, INK, MUTED, ROOT, svg, text

USER = "charithkatamoni-oss"
ENDPOINT = f"https://github.com/users/{USER}/contributions"
DATA = ROOT / "data/contributions.json"
ART = ROOT / "assets/contrib-heatmap.svg"
PHONE = ROOT / "assets/contrib-mobile.svg"
DAY = dt.timedelta(days=1)
PALETTE = ("#1a3043", "#19798d", "#26b4c6", "#51e1e9", "#a4f9ee")
REVEAL = """@keyframes reveal {
  from {opacity:0; transform:translateY(-5px)}
  to {opacity:1; transform:translateY(0)}
}
@media (prefers-reduced-motion:no-preference) {
.day {animation:reveal .24s ease-out both}
}"""


class Calendar(HTMLParser):
    """The tooltip 'for' points to the cell ID. Markup order is irrelevant."""

    def __init__(self):
        super().__init__()
        self.cells = {}
        self.tips = {}
        self.title = ""
        self.tip = None
        self.in_heading = False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag in ("td", "rect") and a.get("data-date"):
            key = a.get("id") or a["data-date"]
            if key in self.cells:
                raise ValueError(f"Duplicate cell {key}")
            self.cells[key] = a
        if tag == "tool-tip" and a.get("for"):
            self.tip = a["for"]
            self.tips[self.tip] = ""
        if (
            tag in ("h2", "h3")
            and a.get("id") == "js-contribution-activity-description"
        ):
            self.in_heading = True

    def handle_endtag(self, tag):
        if tag == "tool-tip":
            self.tip = None
        if tag in ("h2", "h3"):
            self.in_heading = False

    def handle_data(self, data):
        if self.tip:
            self.tips[self.tip] += data
        if self.in_heading:
            self.title += data

    def extract(self):
        days = {}
        for key, a in self.cells.items():
            date = dt.date.fromisoformat(a["data-date"])
            if date in days:
                raise ValueError(f"Duplicate day {date}")
            level = int(a["data-level"])
            if "data-count" in a:
                count = int(a["data-count"])
            else:
                label = self.tips.get(key) or a.get("aria-label") or ""
                result = re.search(
                    r"\b(no|[0-9][0-9,]*)\s+contributions?\b", label, re.IGNORECASE
                )
                if not result:
                    raise ValueError(f"Missing contribution count for {date}")
                number = result[1].lower().replace(",", "")
                count = 0 if number == "no" else int(number)
            if (
                not (0 <= level < len(PALETTE))
                or count < 0
                or bool(count) != bool(level)
            ):
                raise ValueError(f"Inconsistent intensity for {date}")
            days[date] = (count, level)
        validate(days)
        heading = re.search(
            r"([0-9][0-9,]*)\s+contributions?\b", self.title, re.IGNORECASE
        )
        if heading and int(heading[1].replace(",", "")) != sum(
            c for c, _ in days.values()
        ):
            raise ValueError("Day counts disagree with GitHub's displayed total")
        return dict(sorted(days.items()))


def validate(days):
    if not 360 <= len(days) <= 373 or max(days) - min(days) != (len(days) - 1) * DAY:
        raise ValueError(
            "Incomplete GitHub calendar. Keeping the last successful snapshot."
        )


def parse(html):
    parser = Calendar()
    parser.feed(html)
    parser.close()
    return parser.extract()


def download():
    request = Request(
        ENDPOINT,
        headers={
            "User-Agent": f"{USER}-profile-calendar/1.0",
            "Accept-Language": "en-US,en;q=0.8",
            "Accept": "text/html",
        },
    )
    for attempt in range(3):
        try:
            with urlopen(request, timeout=25) as response:
                days = parse(response.read().decode("utf-8"))
            today = dt.datetime.now(dt.UTC).date()
            if abs((today - max(days)).days) > 1:
                raise ValueError("GitHub supplied an outdated calendar")
            return days
        except (URLError, TimeoutError):
            if attempt == 2:
                raise
            time.sleep(3 * (attempt + 1))


def snapshot(days):
    validate(days)
    days = dict(sorted(days.items()))
    total = sum(v[0] for v in days.values())
    monthly = Counter()
    longest = current = 0
    best_day = max(days, key=lambda d: days[d][0])
    for date, (count, _) in days.items():
        monthly[date.isoformat()[:7]] += count
        current = current + 1 if count else 0
        longest = max(longest, current)
    return {
        "username": USER,
        "source": ENDPOINT,
        "through": max(days).isoformat(),
        "total": total,
        "active_days": sum(count > 0 for count, _ in days.values()),
        "longest_streak": longest,
        "streak_through_last_day": current,
        "best_day": best_day.isoformat() if total else None,
        "best_day_count": days[best_day][0],
        "monthly": dict(monthly),
        "day_fields": ["count", "level"],
        "days": {d.isoformat(): list(v) for d, v in days.items()},
    }


def render(days, mobile=False):
    data = snapshot(days)
    start, end = min(days), max(days)
    sunday = start - ((start.weekday() + 1) % 7) * DAY
    columns = (end - sunday).days // 7 + 1
    split = (columns + 1) // 2 if mobile else columns
    w, h = (528, 392) if mobile else (936, 248)
    pitch = min(16, (w - 90) / split)
    width = pitch - 3
    x0, y0 = 66, 82

    def column(d):
        return (d - sunday).days // 7

    title = f"{data['total']:,} contribution" + ("s" if data["total"] != 1 else "")
    as_of = f"{end.day} {calendar.month_abbr[end.month]} {end.year}"
    parts = [
        text(24, 34, "$ contributions", 18, CYAN, 600),
        text(w - 26, 34, f"through {as_of}", 15, MUTED, align="end"),
        f'<path d="M24 49H{w - 24}" stroke="{EDGE}"/>',
    ]
    for row, name in ((1, "Mon"), (3, "Wed"), (5, "Fri")):
        for panel in range(2 if mobile else 1):
            parts.append(
                text(24, round(y0 + row * pitch + 11 + 144 * panel, 2), name, 13, MUTED)
            )
    for day, (count, level) in sorted(days.items()):
        col = column(day)
        row = (day.weekday() + 1) % 7
        panel, offset = divmod(col, split)
        x, y = x0 + offset * pitch, y0 + row * pitch + 144 * panel
        if day.day == 1 and offset >= split - 2 and mobile and panel == 0:
            parts.append(text(x0, 215, calendar.month_abbr[day.month], 13, MUTED))
        elif day.day == 1 and offset < split - 2:
            parts.append(
                text(
                    round(x, 2),
                    71 + 144 * panel,
                    calendar.month_abbr[day.month],
                    13,
                    MUTED,
                )
            )
        delay = 60 + col * 15 + row * 27
        parts.append(
            f'<rect class="day" x="{x:.2f}" y="{y:.2f}" width="{width:.2f}" height="{width:.2f}" '
            f'rx="2.8" fill="{PALETTE[level]}" style="animation-delay:{delay}ms">'
            f"<title>{day.isoformat()} · {count}</title></rect>"
        )
    parts.extend(
        [
            text(24, h - 23, title, 17 if mobile else 18, INK, 600),
            text(284, h - 23, f"{data['active_days']} active days", 15, MUTED)
            if not mobile
            else "",
            text(w - 216, h - 23, "Less", 14, MUTED),
            text(w - 26, h - 23, "More", 14, MUTED, align="end"),
        ]
    )
    for index, c in enumerate(PALETTE):
        parts.append(
            f'<rect x="{w - 166 + index * 19}" y="{h - 35}" width="13" height="13" rx="3" fill="{c}"/>'
        )
    desc = f"GitHub contributions from {start} through {end} on {data['active_days']} active days."
    return svg(w, h, title, desc, "\n".join(parts), REVEAL)


def save(days):
    data = snapshot(days)
    art = render(days)
    import xml.etree.ElementTree as ET

    phone = render(days, mobile=True)
    ET.fromstring(art)
    ET.fromstring(phone)
    if DATA.exists():
        previous = json.loads(DATA.read_text(encoding="utf-8"))
        if data["through"] < previous["through"]:
            raise ValueError("Refusing to overwrite the calendar with older data")
        if (
            previous["total"]
            and not data["total"]
            and previous["best_day"] >= min(data["days"])
        ):
            raise ValueError("Unexpected empty calendar, retaining last good snapshot")
    # Only update the two generated files after both have been validated.
    DATA.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    ART.write_text(art, encoding="utf-8")
    PHONE.write_text(phone, encoding="utf-8")
    print(
        f"{data['through']} · {data['total']} contributions · {data['active_days']} active days"
    )


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--offline",
        action="store_true",
        help="Rebuild using the committed daily counts",
    )
    args = parser.parse_args()
    if args.offline:
        counts = json.loads(DATA.read_text(encoding="utf-8"))["days"]
        save(
            {dt.date.fromisoformat(key): tuple(value) for key, value in counts.items()}
        )
    else:
        save(download())
