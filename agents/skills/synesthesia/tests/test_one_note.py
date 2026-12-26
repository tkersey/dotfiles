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

    def test_lifting_now_and_replaying_an_old_lift(self):
        self.assertEqual(self.play("A", "A", "A", "A"), ["None", "Off", "Off", "Off", "Off"])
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
        self.assertEqual(self.play("reset"), ["None", "Off", "Off", "Off", "Off"])
        self.assertEqual(self.page.input_value("#listen"), "Sound off")
        self.assertTrue(self.page.is_disabled("#echo"))


if __name__ == "__main__":
    unittest.main()
