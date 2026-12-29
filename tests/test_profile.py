"""Public calendar, rendering and README checks. No network or third-party packages."""

import datetime as dt
import json
import re
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import contributions as c
import profile_art as art

NS = "{http://www.w3.org/2000/svg}"
START = dt.date(2026, 1, 4)


def document(changes=None, length=367, expected=9, omit=None, direct=False):
    """Simulate GitHub's weekday-row order, with tooltips outside the table."""
    if changes is None:
        changes = {2: (1, 1), 3: (3, 2), 4: (5, 4)}
    head = f'<h2 id="js-contribution-activity-description">{expected:,} contributions in the last year</h2>'
    cells, tips = [], []
    for weekday in range(7):
        for i in range(weekday, length, 7):
            if i == omit:
                continue
            date = START + c.DAY * i
            count, level = changes.get(i, (0, 0))
            label = f"{count or 'No'} contribution{'s' if count != 1 else ''} on {date:%B %d}."
            name = f"contribution-day-component-{weekday}-{i // 7}"
            attr = f'data-count="{count}"' if direct else ""
            cells.append(
                f'<td data-date="{date}" data-level="{level}" id="{name}" {attr}></td>'
            )
            if not direct:
                tips.append(
                    f'<tool-tip for="{name}" popover="manual">{label}</tool-tip>'
                )
    return head + "<table>" + "".join(cells) + "</table>" + "".join(reversed(tips))


class CalendarTests(unittest.TestCase):
    def test_text_tooltips_and_sorted_dates(self):
        days = c.parse(document())
        data = c.snapshot(days)
        self.assertEqual(list(days), sorted(days))
        self.assertEqual(len(days), 367)
        self.assertEqual(data["total"], 9)
        self.assertEqual(data["active_days"], 3)
        self.assertEqual(data["longest_streak"], 3)
        self.assertEqual(data["streak_through_last_day"], 0)
        self.assertEqual(data["best_day"], "2026-01-08")
        self.assertEqual(data["monthly"]["2026-01"], 9)

    def test_direct_counts_and_year_boundary(self):
        days = c.parse(
            document({364: (1, 1), 365: (2, 1), 366: (2, 1)}, expected=5, direct=True)
        )
        self.assertEqual(c.snapshot(days)["streak_through_last_day"], 3)
        self.assertEqual(c.snapshot(days)["monthly"]["2027-01"], 5)

    def test_zero_and_thousands(self):
        self.assertIsNone(c.snapshot(c.parse(document({}, expected=0)))["best_day"])
        html = document({0: (1200, 4)}, expected=1200).replace(
            "1200 contribution", "1,200 contribution"
        )
        self.assertEqual(c.snapshot(c.parse(html))["total"], 1200)

    def test_refuse_partial_html_or_invalid_counts(self):
        cases = [
            document(omit=20),
            document(length=35),
            "<html>Unavailable</html>",
            document(expected=17),
            document().replace("1 contribution on", "unknown on"),
            document({0: (1, 0)}, expected=1),
            document({1: (1, 6)}, expected=1),
            document().replace("2026-01-05", "2026-01-04"),
        ]
        for index, html in enumerate(cases):
            with self.subTest(case=index), self.assertRaises(ValueError):
                c.parse(html)

    def test_reject_older_or_empty_replacement(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)
            with patch.multiple(
                c,
                DATA=path / "test.json",
                ART=path / "wide.svg",
                PHONE=path / "phone.svg",
            ):
                c.save(c.parse(document()))
                before = {p.name: p.read_bytes() for p in path.iterdir()}
                for bad in [document(length=366), document({}, expected=0)]:
                    with self.assertRaises(ValueError):
                        c.save(c.parse(bad))
                    self.assertEqual(
                        before, {p.name: p.read_bytes() for p in path.iterdir()}
                    )

    def test_snapshot_matches_both_calendars(self):
        saved = json.loads(c.DATA.read_text(encoding="utf-8"))
        days = {dt.date.fromisoformat(d): v for d, v in saved["days"].items()}
        self.assertEqual(saved, c.snapshot(days))
        for mobile, path in [(False, c.ART), (True, c.PHONE)]:
            xml = c.render(days, mobile)
            self.assertEqual(path.read_text(encoding="utf-8"), xml)
            cells = ET.fromstring(xml).findall(f'.//{NS}rect[@class="day"]')
            self.assertEqual(len(cells), len(days))
            self.assertEqual(
                len({(cell.get("x"), cell.get("y")) for cell in cells}), len(days)
            )
            for cell, (day, (count, level)) in zip(cells, sorted(days.items())):
                self.assertEqual(cell.get("fill"), c.PALETTE[level])
                self.assertEqual(cell.find(NS + "title").text, f"{day} · {count}")

    def test_rolling_window_positions(self):
        for offset in range(7):
            days = {START + c.DAY * (i + offset): (0, 0) for i in range(371)}
            for mobile in [True, False]:
                doc = ET.fromstring(c.render(days, mobile))
                coords = doc.findall(f'.//{NS}rect[@class="day"]')
                self.assertTrue(
                    all(
                        float(r.get("x")) + float(r.get("width"))
                        < int(doc.get("width"))
                        and float(r.get("y")) + float(r.get("height"))
                        < int(doc.get("height"))
                        for r in coords
                    )
                )


class ProfileTests(unittest.TestCase):
    def test_preview_images_are_local_and_self_contained(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        assets = re.findall(r'(?:srcset|src)="(\./assets/[^"]+)"', readme)
        self.assertEqual(len(assets), 4)
        for src in assets:
            xml = (ROOT / src).read_text(encoding="utf-8")
            svg = ET.fromstring(xml)
            self.assertIn("prefers-reduced-motion", xml)
            self.assertIsNotNone(svg.find(NS + "title"))
            self.assertNotRegex(
                xml, r"<script|<image|<foreignObject|@import|href=|url\(https|infinite"
            )
            self.assertTrue(svg.findall(".//" + NS + "text"))
        for term in (
            "Apache Kafka",
            "CI/CD",
            "GitHub Actions",
            "AWS",
            "SQL",
            "DevTeam AI",
        ):
            self.assertIn(term, readme)

    def test_only_text_in_portrait(self):
        grid = (ROOT / "data/portrait.txt").read_text(encoding="ascii").splitlines()
        self.assertEqual(len(grid), 80)
        self.assertTrue(all(len(line) <= 128 for line in grid))
        xml = ET.fromstring("<svg>" + art.portrait(0, 0, 1) + "</svg>")
        self.assertEqual(
            sum(len(t.text or "") for t in xml.iter("text")),
            sum(len(line.replace(" ", "")) for line in grid),
        )


if __name__ == "__main__":
    unittest.main()
