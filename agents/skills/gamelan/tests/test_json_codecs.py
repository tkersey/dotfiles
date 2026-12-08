"""Format-2 codec compatibility and caller-independent traversal."""
import json
import sys
import unittest
from unittest.mock import patch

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

    def test_lexeme_admits_exact_json_numbers_without_machine_numeric_limits(self):
        class Text(str):
            pass

        for value in (None, 1, [], bytearray(b"1"), Text("1"), "", "+1", ".2", "1.",
                      "01", "1e", "1e+", " 1", "1\n", "NaN", "Infinity", "١٢", "-0xF"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                cli.Lexeme(value)
        for value in ("0", "-0", "2", "0.000", "-20.12e+23", "1E-4000", "9" * 700, "1e99999"):
            with self.subTest(value=value):
                self.assertEqual(cli.Lexeme(value).text, value)
        self.assertIs(type(cli.lexical_json(str(-(2**63)))), int)
        self.assertIs(type(cli.lexical_json(str(2**63 - 1))), int)
        self.assertEqual(cli.lexical_json("9" * 700), cli.Lexeme("9" * 700))
        self.assertEqual(cli.lexical_json("0.00100E+3"), cli.Lexeme("0.00100E+3"))
        with self.assertRaises(ValueError):
            cli.decode(str(2**63))

    def test_program_and_event_use_their_detached_canonical_parse_once(self):
        from test_gamelan import ROOT
        program = cli.read(ROOT / "assets/two-researchers.json")
        data = {"observation": ["original"]}
        with patch.object(cli, "decode", wraps=cli.decode) as read:
            machine = cli.Machine(program)
            machine.fold("Start", data)
        for value in (program, data):
            self.assertEqual([call.args[0] for call in read.call_args_list].count(cli.encode(value)), 1)
        program["stimuli"].clear()
        self.assertEqual(machine.program["stimuli"], ["Start"])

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
