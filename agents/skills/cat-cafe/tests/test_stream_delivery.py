"""Exercise delivery through the same result endpoints used by both CAT CLIs."""
import codecs
import contextlib
import io
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import cat_cafe
import server


class ShortText(io.StringIO):
    def write(self, data):
        return super().write(data[:2])


class ShortBytes(io.BytesIO):
    def write(self, data):
        return super().write(data[:2])


class StreamDelivery(unittest.TestCase):
    payload = '{"id":"café-🎉"}'

    def test_short_primary_and_recovery(self):
        for emit in (lambda: cat_cafe._emit(self.payload, 0, 1, "operation"),
                     lambda: server._emit(self.payload, 0, 1)):
            for sink in (ShortText(), ShortBytes()):
                with contextlib.redirect_stdout(sink):
                    self.assertEqual(emit(), 0)
                actual = sink.getvalue()
                self.assertEqual(actual.decode() if isinstance(actual, bytes) else actual, self.payload + "\n")
            err = ShortBytes()
            with contextlib.redirect_stdout(None), contextlib.redirect_stderr(err):
                self.assertEqual(emit(), 1)
            self.assertEqual(json.loads(err.getvalue().decode().splitlines()[-1]), json.loads(self.payload))

    def test_codec_streams_without_encoding_metadata(self):
        for emit in (lambda: cat_cafe._emit(self.payload, 0, 1, "operation"),
                     lambda: server._emit(self.payload, 0, 1, fallback="false")):
            raw = io.BytesIO()
            channel = codecs.StreamReaderWriter(raw, codecs.getreader("utf-8"), codecs.getwriter("utf-8"))
            with contextlib.redirect_stdout(channel):
                self.assertEqual(emit(), 0)
            self.assertEqual(raw.getvalue(), (self.payload + "\n").encode())
        for module in (cat_cafe, server):
            out, err = io.BytesIO(), io.BytesIO()
            recovery = codecs.StreamReaderWriter(err, codecs.getreader("utf-16"), codecs.getwriter("utf-16"))
            with contextlib.redirect_stdout(codecs.getwriter("utf-16")(out)), \
                    contextlib.redirect_stderr(recovery):
                if module is server:
                    self.assertEqual(server._emit(self.payload, 0, 1, fallback="false"), 1)
                    self.assertEqual(out.getvalue(), b"false\n")
                else:
                    self.assertEqual(cat_cafe._emit(self.payload, 0, 1, "operation"), 1)
                    self.assertEqual(out.getvalue(), b"")
            self.assertEqual(json.loads(err.getvalue().decode().splitlines()[-1]), json.loads(self.payload))

    def test_an_already_shifted_encoder_preserves_cat_frame(self):
        raw = io.BytesIO()
        with io.TextIOWrapper(raw, encoding="iso2022_jp") as stream:
            stream.write("判")
            stream.flush()
            offset = raw.tell()
            with contextlib.redirect_stdout(stream):
                self.assertEqual(cat_cafe._emit('{"ok":true}', 0, 1, "operation"), 0)
            self.assertEqual(raw.getvalue()[offset:], b'{"ok":true}\n')

    def test_invalid_write_counts_recover_the_original_frame(self):
        for invalid in (None, 0, -1, True, 10000):
            class Stops(io.StringIO):
                stopped = False

                def write(self, text):
                    if not self.tell():
                        return super().write(text[:2])
                    if self.stopped:
                        raise AssertionError("writer retried an invalid count")
                    self.stopped = True
                    return invalid
            for emit in (lambda: cat_cafe._emit(self.payload, 0, 1, "operation"),
                         lambda: server._emit(self.payload, 0, 1, fallback="false")):
                out, err = Stops(), ShortText()
                with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                    self.assertEqual(emit(), 1)
                self.assertEqual(out.getvalue(), self.payload[:2])
                self.assertEqual(err.getvalue().splitlines()[-1], self.payload)
