# /// script
# dependencies = ["pillow", "playwright"]
# ///
"""Run with uv run tests/test_regressions.py in the skill directory, with Chrome installed."""

import json
import os
import subprocess
import tempfile
import unittest
from itertools import combinations
from pathlib import Path

from PIL import Image
from playwright.sync_api import sync_playwright

SKILL = Path(__file__).resolve().parents[1]
CANVAS = (SKILL / "canvas/canvas.js").as_uri()


class TasteRegressionTests(unittest.TestCase):
    def setUp(self):
        workspace = tempfile.TemporaryDirectory()
        self.addCleanup(workspace.cleanup)
        self.workspace = Path(workspace.name)

    def measure(self, *args):
        return subprocess.run(
            ["node", SKILL / "measure.mjs", *args],
            check=True, capture_output=True, text=True, timeout=90,
        ).stdout

    def test_pixel_and_transparency(self):
        source = self.workspace / "swatch.png"
        image = Image.new("RGBA", (3, 3), (255, 255, 255, 255))
        image.putpixel((1, 1), (0, 0, 0, 255))
        image.save(source)
        self.assertIn("1,1  #000000", self.measure("pick", source, "1,1"))
        for alpha, expected in [(128, ["#ff0000"]), (0, [])]:
            with self.subTest(alpha=alpha):
                Image.new("RGBA", (3, 3), (255, 0, 0, alpha)).save(source)
                output = self.workspace / str(alpha)
                self.measure("image", source, output)
                palette = json.loads((output / "palette.json").read_text())["palette"]
                self.assertEqual([color["hex"] for color in palette], expected)
                with Image.open(output / "grid.png") as grid:
                    self.assertEqual(grid.size, (3, 3))

    def test_consent_scope(self):
        fixture = self.workspace / "site.html"
        fixture.write_text("""
            <title>Reference</title>
            <button onclick="document.title='Invitation accepted'">Accept invitation</button>
            <dialog open aria-label="Cookie recipe"><button onclick="document.title='Recipe changed'">Accept</button></dialog>
            <dialog open aria-label="Cookie consent">
                <button onclick="document.title='Invitation accepted'">Accept invitation</button>
                <button onclick="document.title='Cookie choice recorded';this.parentElement.close()">Accept all cookies</button>
            </dialog>
        """)
        output = self.workspace / "capture"
        self.measure("site", fixture.as_uri(), output)
        self.assertEqual(json.loads((output / "digest.json").read_text())["title"], "Cookie choice recorded")

    def test_image_canvas_and_distinct_headlines(self):
        fixture = self.workspace / "index.html"
        names = ["Palette", "Signature", "Application", "Paper", "Material", "Finish"]
        titles = ["Session", "Sessions", "Constructor", "Paper", "Material", "Finish"]
        cards = "".join(
            f'<template id="p{i}" data-name="{name}" data-w="320" data-h="100">'
            f'<style>:host{{display:block;background:white}}span{{font:32px system-ui}}</style>'
            f'<span>{title}</span></template>'
            for i, (name, title) in enumerate(zip(names, titles))
        )
        fixture.write_text(f'''<!doctype html><html data-image-text-styles="0"><head><title>Study</title>
            <script src="{CANVAS}"></script><style>:root{{--ink:#111;--ground:white;--gap:8px;--radius:4px}}</style>
            </head><body><!-- Feels: crisp
Rules:
- Use 8px spacing
- Use 4px corners
- Use 32px headlines
Swaps: none
Avoid: shadows -->{cards}</body></html>''')
        output = self.workspace / "pieces"
        self.assertIn("No problems.", self.measure("check", fixture, output))
        self.assertEqual(len(list(output.glob("*.png"))), len(names))

    def test_packing_and_reload(self):
        file = self.workspace / "canvas.html"
        sizes = [(200, 100), (400, 900), (500, 900), (250, 200), (330, 200)]

        def write_canvas(items):
            cards = "".join(f'<template id="p{i}" data-name="Piece {i}" data-w="{w}"><div style="height:{h}px"></div></template>'
                            for i, (w, h) in enumerate(items))
            file.write_text(f'<script src="{CANVAS}"></script>{cards}')

        def positions(page):
            page.evaluate("""async () => {
                await document.fonts.ready;
                for (let i=0; i<3; i++) await new Promise(requestAnimationFrame);
            }""")
            return page.locator(".tc-item").evaluate_all("""els => els.map(el => {
                const m = new DOMMatrix(el.style.transform);
                return [m.e, m.f];
            })""")

        write_canvas(sizes)
        with sync_playwright() as pw:
            browser = pw.chromium.launch(channel="chrome", executable_path=os.getenv("CHROME_PATH"))
            page = browser.new_page()
            page.goto(file.as_uri())
            rectangles = [(*point, *size) for point, size in zip(positions(page), sizes, strict=True)]
            for (x, y, w, h), (u, v, s, t) in combinations(rectangles, 2):
                self.assertTrue(x + w <= u or u + s <= x or y + h <= v or v + t <= y)
            page.locator(".tc-handle").first.press("Shift+ArrowDown")
            moved = positions(page)
            page.reload()
            self.assertEqual(positions(page), moved)
            write_canvas([*sizes, (230, 400)])
            page.reload()
            new = positions(page)
            self.assertEqual(new[:-1], moved)
            self.assertGreaterEqual(new[-1][1], max(y + h for (_, y), (_, h) in zip(moved, sizes)))
            browser.close()


if __name__ == "__main__":
    unittest.main()
