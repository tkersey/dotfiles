"""Format-2 codec compatibility and caller-independent traversal."""
import json
import sys
import unittest

from test_gamelan import cli


class CodecTests(unittest.TestCase):
    def test_boundary_document_retains_exact_paths_and_canonical_bytes(self):
        levels = cli.MAX_NESTING - 3
        prefix, suffix = '{"child":' * levels, "}" * levels
        data = prefix + '{"z":1.200,"a":[1E+2,9223372036854775808]}' + suffix
        document = '{"data":' + data + '}'
        tree = json.loads(document)
        canonical = json.dumps(tree, sort_keys=True, ensure_ascii=True, separators=(",", ":"))
        vm_text = "[" * cli.MAX_NESTING + '"\\ud83d\\ude00"' + "]" * cli.MAX_NESTING
        path = ["child"] * levels
        expected_numbers = [{"path": path + ["z"], "text": "1.200"},
                            {"path": path + ["a", 0], "text": "1E+2"},
                            {"path": path + ["a", 1], "text": "9223372036854775808"}]

        def check():
            self.assertEqual(cli.encode(cli.decode(vm_text)), vm_text)
            self.assertEqual(cli.encode(cli.external_json(document)), canonical)
            self.assertTrue(cli._conforms(cli.external_json(document), tree))
            cli._expanded(tree)
            exact = cli._exact_projection(document, cli._NoCapture())
            self.assertEqual(exact["numbers"], expected_numbers)
            leaf = exact["value"]
            for _ in range(levels):
                leaf = leaf["child"]
            self.assertEqual(list(leaf.items()), [("a", [None, None]), ("z", None)])

        def descend(frames):
            if frames:
                return descend(frames - 1)
            check()

        check()
        limit = sys.getrecursionlimit()
        try:
            sys.setrecursionlimit(220)
            descend(110)
        finally:
            sys.setrecursionlimit(limit)

    def test_syntax_errors_match_the_native_decoder(self):
        for text in ("", "\ufeff{}", '{"x" 1}', '{"x": }', '[0 1]', '{"x":0, }',
                     '[0, ]', '["unclosed', '{"x":[}', 'true false', '{"x":0,'):
            with self.subTest(text=text):
                with self.assertRaises(json.JSONDecodeError) as native:
                    json.loads(text)
                with self.assertRaises(json.JSONDecodeError) as actual:
                    cli.decode(text)
                self.assertEqual((actual.exception.msg, actual.exception.pos),
                                 (native.exception.msg, native.exception.pos))
