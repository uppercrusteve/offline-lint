import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from offlinelint import baseline as bl
from offlinelint import engine
from offlinelint.cli import main


def write(root: Path, name: str, text: str) -> Path:
    p = root / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")
    return p


class RuleTest(unittest.TestCase):
    def codes(self, rel, text, ext):
        return [f.code for f in engine.scan_text(rel, text, ext)]

    def test_mermaid_block(self):
        self.assertEqual(
            self.codes("a.md", "# t\n\n```mermaid\ngraph TD;A-->B\n```\n", ".md"),
            ["O101"],
        )

    def test_mermaid_only_in_markdown(self):
        self.assertEqual(self.codes("a.py", 'md = "```mermaid"', ".py"), [])

    def test_renderer_url(self):
        self.assertEqual(
            self.codes("a.md", "![x](https://mermaid.ink/img/abc)", ".md"), ["O102"]
        )
        self.assertIn("O102", self.codes("a.md", "见 kroki.io", ".md"))

    def test_plain_url_not_flagged(self):
        self.assertEqual(self.codes("a.md", "见 https://example.com/x", ".md"), [])

    def test_network_calls(self):
        self.assertEqual(
            self.codes("a.py", "import requests\nrequests.get(u)", ".py"), ["O103"]
        )
        self.assertEqual(self.codes("a.sh", "curl -sS $U", ".sh"), ["O103"])
        self.assertIn("O103", self.codes("a.mjs", "await fetch(u)", ".mjs"))

    def test_abs_paths(self):
        self.assertIn("O104", self.codes("a.md", "见 D:/codingspace/x.md", ".md"))
        self.assertIn("O104", self.codes("a.md", "见 /Users/me/x", ".md"))

    def test_relative_path_not_flagged(self):
        self.assertEqual(self.codes("a.md", "见 ./x/y.md", ".md"), [])

    def test_line_numbers(self):
        f = engine.scan_text("a.md", "1\n2\n```mermaid\nx\n```\n", ".md")[0]
        self.assertEqual(f.line, 3)

    def test_snippet_is_evidence(self):
        f = engine.scan_text("a.md", "![x](https://mermaid.ink/i)", ".md")[0]
        self.assertIn("mermaid.ink", f.snippet)
        self.assertEqual(len(f.fingerprint), 16)


class WalkTest(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())

    def test_skips_noise_dirs_and_exts(self):
        write(self.root, ".git/config.md", "```mermaid\nx\n```")
        write(self.root, "node_modules/a.md", "```mermaid\nx\n```")
        write(self.root, "keep.md", "```mermaid\nx\n```")
        write(self.root, "ignored.png", "```mermaid")
        hits = engine.scan(self.root)
        self.assertEqual([f.path for f in hits], ["keep.md"])

    def test_skips_oversized_file(self):
        p = write(self.root, "big.md", "x")
        with open(p, "ab") as fh:
            fh.write(b"y" * (engine.MAX_FILE + 10))
        self.assertEqual(engine.scan(self.root), [])

    def test_relative_paths_only(self):
        write(self.root, "d/e.md", "```mermaid\nx\n```")
        self.assertEqual(engine.scan(self.root)[0].path, "d/e.md")


class BaselineTest(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.bp = self.dir / bl.BASELINE_NAME
        self.findings = engine.scan_text("a.md", "```mermaid\nx\n```", ".md")

    def test_missing_baseline_is_empty(self):
        self.assertEqual(bl.load(self.bp), {})

    def test_broken_baseline_is_empty(self):
        self.bp.write_text("{nope", encoding="utf-8")
        self.assertEqual(bl.load(self.bp), {})

    def test_save_and_load(self):
        bl.save(self.bp, [f.fingerprint for f in self.findings])
        self.assertEqual(bl.load(self.bp), {self.findings[0].fingerprint: 1})

    def test_split_respects_counts(self):
        fp = self.findings[0].fingerprint
        fresh, known = bl.split(self.findings + self.findings, {fp: 1})
        self.assertEqual(len(known), 1)
        self.assertEqual(len(fresh), 1)


class CliTest(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())

    def call(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = main(list(argv))
        return code, out.getvalue() + err.getvalue()

    def test_clean_tree(self):
        write(self.root, "a.md", "# t\n正常文字\n")
        self.assertEqual(self.call(str(self.root))[0], 0)

    def test_error_fails(self):
        write(self.root, "a.md", "```mermaid\nx\n```\n")
        self.assertEqual(self.call(str(self.root))[0], 1)

    def test_warn_passes_but_strict_fails(self):
        write(self.root, "a.sh", "curl -sS u\n")
        self.assertEqual(self.call(str(self.root))[0], 0)
        self.assertEqual(self.call(str(self.root), "--strict")[0], 1)

    def test_update_baseline_freezes(self):
        write(self.root, "a.md", "```mermaid\nx\n```\n")
        self.assertEqual(self.call(str(self.root), "--update-baseline")[0], 0)
        self.assertEqual(self.call(str(self.root))[0], 0)
        write(self.root, "b.md", "```mermaid\ny\n```\n")
        code, out = self.call(str(self.root))
        self.assertEqual(code, 1)
        self.assertIn("b.md", out)

    def test_json_shape(self):
        write(self.root, "a.md", "```mermaid\nx\n```\n")
        code, out = self.call(str(self.root), "--json")
        data = json.loads(out)
        self.assertEqual(code, 1)
        self.assertEqual(data["errors"], 1)
        self.assertEqual(len(data["findings"]), 1)
        self.assertIn("fingerprint", data["findings"][0])

    def test_missing_dir(self):
        self.assertEqual(self.call(str(self.root / "nope"))[0], 2)


if __name__ == "__main__":
    unittest.main()
