"""Run scripts/test-skills.sh --strict --suite synesthesia-browser."""

import os
import unittest
from pathlib import Path

from playwright.sync_api import sync_playwright


MODEL = Path(__file__).resolve().parents[1] / "assets" / "one-note.html"


class OneNote(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        driver = sync_playwright().start()
        cls.addClassCleanup(driver.stop)
        cls.browser = driver.chromium.launch(executable_path=os.getenv("SYNESTHESIA_CHROMIUM") or None)
        cls.addClassCleanup(cls.browser.close)

    def setUp(self):
        self.page = self.browser.new_page(offline=True, viewport={"width": 320, "height": 800})
        self.addCleanup(self.page.close)
        self.page.goto(MODEL.as_uri())

    def test_all_legal_histories_through_ten_gestures(self):
        # Independently track physical contact by parity. An echo toggles neither bit.
        checked = self.page.evaluate("""() => {
          function visit(keys, held, canEcho) {
            const play = instrument()
            let step
            for (const key of keys) step = play(key)
            if (keys.length && step?.sound[3] !== Boolean(held)) throw Error(keys.join(' '))
            if (keys.length === 10) return 1
            return Number(keys.length > 0)
              + visit([...keys, 'A'], held ^ 1, canEcho || (held & 1))
              + visit([...keys, 'B'], held ^ 2, canEcho || (held & 2))
              + (canEcho ? visit([...keys, 'echo'], held, true) : 0)
          }
          return visit([], 0, false)
        }""")
        self.assertEqual(checked, 32806)

    def play(self, *keys):
        for key in keys:
            self.page.click("#" + key)
        return self.page.locator("tbody td:last-child").all_text_contents()

    def test_overlap_and_replay(self):
        self.assertTrue(self.page.is_disabled("#echo"))
        self.assertEqual(self.play("A", "B", "A"), ["B", "Off ×", "On", "On", "On"])
        self.assertEqual(self.play("echo"), ["B", "Off ×", "Off ×", "On", "On"])
        self.play("echo", "echo", "echo")
        self.assertEqual(self.page.locator("thead th").count(), 8)
        self.assertEqual(self.page.locator("thead th:last-child").inner_text(), "Now")
        self.assertTrue(self.page.evaluate("document.documentElement.scrollWidth <= innerWidth"))
        self.assertEqual(self.play("B"), ["None", "Off", "Off", "Off", "Off"])

    def test_same_window_different_next_lift(self):
        windows = []
        for prefix, press in [("ABBBB", 1), ("BBABB", 2)]:
            self.play("reset", *prefix, *(["echo"] * 6))
            self.assertEqual(self.page.text_content("#origins"), "")
            self.assertEqual(self.page.locator("thead th").all_inner_texts()[1:-1],
                             ["↺B\n#3"] * 6)
            windows.append((self.page.inner_text("body"), self.page.inner_html("table")))
            self.page.click("#threads summary")
            self.page.get_by_text(f"A #{press} · past the left edge", exact=True).wait_for()
            self.assertEqual(self.play("A"), ["None", "Off", "Off", "Off", "Off"])
            self.assertIn(f"Lift A, press {press}.", self.page.inner_text("#summary"))
            self.assertEqual(self.page.inner_text("#origins"), "No fingers down")
            self.page.click("#threads summary")
        self.assertEqual(windows[0], windows[1])

    def test_disagreement_strips(self):
        # Use only the six displayed columns, as in the tracing exercise.
        self.play("A", "B", "A", "echo", "A", "B")

        def strip(name):
            row = self.page.get_by_role("row", name=name)
            cells = row.locator("td[aria-label]").all()
            self.assertEqual(len(cells), 6)
            return {i for i, cell in enumerate(cells, 1)
                    if "mismatch" in cell.get_attribute("aria-label")}

        def edges(holes):
            shifted = {i + 1 for i in holes}
            return (holes ^ shifted) & set(range(2, 7))

        switch, count = strip("Switch"), strip("Count")
        self.assertEqual(switch, {3, 4, 6})
        self.assertEqual(count, {4, 6})
        self.assertEqual(switch ^ count, {3})
        self.assertEqual(edges(switch), {3, 5, 6})
        self.assertEqual(edges(switch) - switch, {5})

        # The same edges can have opposite directions.
        self.play("reset", "A", "B", "A", "echo", "B", "A", "echo", "B")
        other = strip("Switch")
        self.assertEqual(other, {1, 2, 5})
        self.assertEqual(edges(other), edges(switch))
        self.assertEqual(edges(other) - other, {3, 6})

    def test_held_press_crosses_edge(self):
        self.page.click("#threads summary")
        self.play("A", "B", "B", "echo", "echo", "echo")
        self.assertEqual(self.page.inner_text("#origins"), "A #1 · in view")
        self.play("B")
        self.assertEqual(self.page.inner_text("#origins"),
                         "A #1 · past the left edge / B #3 · in view")
        self.assertTrue(self.page.evaluate("document.documentElement.scrollWidth <= innerWidth"))
        self.play("A", "A")
        self.assertEqual(self.page.inner_text("#origins"), "B #3 · in view / A #4 · in view")
        self.play("reset")
        self.assertEqual(self.page.inner_text("#origins"), "No fingers down")
        self.assertTrue(self.page.evaluate("!audio"))

    def test_take_a_tracing(self):
        paper = self.page.locator("#tracing")
        select = self.page.get_by_role("button", name="Select tracing")
        self.play("A", "B", "A", "echo", "A", "B")
        self.assertEqual(paper.input_value(), "")
        self.page.click("#threads summary")
        select.click()
        self.assertEqual(paper.evaluate("e => e.value.slice(e.selectionStart, e.selectionEnd)"),
                         "Step\t1\t2\t3\t4\t5\t6\n"
                         "A #1\tPress\tHold\tLift\tEcho\t.\t.\n"
                         "B #2\t.\tPress\tHold\tHold\tHold\tLift\n"
                         "A #3\t.\t.\t.\t.\tPress\tHold")
        self.assertTrue(self.page.evaluate("document.documentElement.scrollWidth <= innerWidth"))
        self.play("reset", "A", "B", "B", *(["echo"] * 6))
        self.assertEqual(paper.input_value(),
                         "Step\t4\t5\t6\t7\t8\t9\n"
                         "A #1\tHold\tHold\tHold\tHold\tHold\tHold\n"
                         "B #2\tEcho\tEcho\tEcho\tEcho\tEcho\tEcho")
        self.page.click("#threads summary")
        self.page.wait_for_function("!document.querySelector('#tracing').value")
        self.page.click("#threads summary")
        self.play("reset")
        self.assertEqual(paper.input_value(), "")
        self.assertTrue(select.is_disabled())
        self.play("B")
        self.assertEqual(paper.input_value(), "Step\t1\nB #1\tPress")

    def test_reader_can_compare_contact_at_lift_and_echo(self):
        # Work entirely on the copied rows. This rule belongs to the reader.
        self.page.click("#threads summary")

        def contacts_at(mark):
            header, *rows = self.page.input_value("#tracing").splitlines()
            _, *steps = header.split("\t")
            threads = [row.split("\t") for row in rows]
            return {int(step): {row[0] for row in threads if row[i] in ("Press", "Hold")}
                    for i, step in enumerate(steps, 1)
                    if any(row[i] == mark for row in threads)}

        self.play("A", "B", "A", "echo", "A", "B")
        self.assertEqual(contacts_at("Lift")[3], contacts_at("Echo")[4])
        self.play("reset", "A", "B", "A", "echo", "B", "A", "echo", "B")
        self.assertEqual(contacts_at("Lift"), {3: {"B #2"}, 5: set()})
        self.assertEqual(contacts_at("Echo"), {4: {"B #2"}, 7: {"A #3"}})

    def test_lifting_now_and_replaying_an_old_lift(self):
        self.assertEqual(self.play("A", "A", "A", "A"), ["None", "Off", "Off", "Off", "Off"])
        self.assertEqual(self.play("B"), ["B", "On", "On", "On", "On"])
        self.assertEqual(self.play("B"), ["None", "Off", "Off", "Off", "Off"])
        self.assertEqual(self.play("reset", "A", "A", "A", "echo"),
                         ["A", "Off ×", "Off ×", "Off ×", "On"])
        self.assertEqual(self.page.locator("thead th").all_inner_texts()[1:5],
                         ["A↓\n#1", "A↑\n#1", "A↓\n#2", "↺A\n#1"])
        self.assertIn("Mismatch for Switch, Count, Finger ID.", self.page.inner_text("#summary"))
        self.assertTrue(self.page.evaluate("!audio"))
        self.page.select_option("#listen", label="Press ID")
        self.page.wait_for_function("audio?.state === 'running' && volume.gain.value > .01")
        self.page.select_option("#listen", label="Finger ID")
        self.page.wait_for_function("volume.gain.value < .001")
        self.assertEqual(self.play("B"), ["A+B", "On", "On", "On", "On"])
        self.assertEqual(self.play("B"), ["A", "Off ×", "Off ×", "Off ×", "On"])
        self.assertEqual(self.play("reset"), ["None", "Off", "Off", "Off", "Off"])
        self.assertEqual(self.page.input_value("#listen"), "Sound off")
        self.assertTrue(self.page.is_disabled("#echo"))


if __name__ == "__main__":
    unittest.main()
