"""Verify delivery of the sole uncommitted receipt through real stream adapters."""
import codecs
import contextlib
import io
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import gamelan_cli as cli


class StreamDelivery(unittest.TestCase):
    def test_short_text_and_binary_deliver_the_complete_result(self):
        class ShortText(io.StringIO):
            def write(self, data):
                return super().write(data[:1])

        class ShortBytes(io.BytesIO):
            def write(self, data):
                return super().write(data[:1])

        text = '{"receipt":"café-🎉"}'
        for stream in (ShortText(), ShortBytes()):
            with contextlib.redirect_stdout(stream):
                self.assertEqual(cli._emit(text, 1, keep=True), 1)
            actual = stream.getvalue()
            self.assertEqual(actual.decode() if isinstance(actual, bytes) else actual, text + "\n")

        out, err = io.BytesIO(), ShortBytes()
        with contextlib.redirect_stdout(codecs.getwriter("utf-16")(out)), \
                contextlib.redirect_stderr(codecs.getwriter("utf-16")(err)):
            self.assertEqual(cli._emit(text, 1, keep=True), 1)
        self.assertEqual(out.getvalue(), b"")
        self.assertEqual(json.loads(err.getvalue().decode().splitlines()[-1]), json.loads(text))

    def test_missing_or_impossible_progress_triggers_receipt_recovery(self):
        text = '{"receipt":123}'
        for invalid in (None, 0, -1, True, 1000):
            class Blocked(io.BytesIO):
                attempted = False

                def write(self, data):
                    if self.attempted:
                        raise AssertionError("writer retried an invalid count")
                    self.attempted = True
                    return invalid
            err = io.StringIO()
            with contextlib.redirect_stdout(Blocked()), contextlib.redirect_stderr(err):
                self.assertEqual(cli._emit(text, 1, keep=True), 1)
            self.assertEqual(err.getvalue().splitlines()[-1], text)
