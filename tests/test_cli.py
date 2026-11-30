import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from planbrief.cli import main


class CliTests(unittest.TestCase):
    def plan(self, text="# Doc\n\n## 方案\n\n换成 FTS5。\n"):
        path = Path(tempfile.mkdtemp()) / "plan.md"
        path.write_text(text, encoding="utf-8")
        return path

    def test_brief_and_serve_together_are_refused(self):
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            self.assertEqual(main([str(self.plan()), "--brief", "--serve"]), 2)
        self.assertIn("pick one", err.getvalue())

    def test_brief_prints_and_exits_zero(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(main([str(self.plan()), "--brief"]), 0)
        self.assertIn("没有意见", out.getvalue())

    def test_missing_file_is_a_sentence(self):
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            self.assertEqual(main(["/no/such/plan.md"]), 2)
        self.assertIn("cannot read", err.getvalue())

    def test_an_empty_plan_says_so(self):
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            self.assertEqual(main([str(self.plan("\n\n\n")), "--brief"]), 2)
        self.assertIn("no headings", err.getvalue())

    def test_an_out_of_range_port_is_a_sentence(self):
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            self.assertEqual(main([str(self.plan()), "--port", "70000"]), 2)
        self.assertIn("between 0 and 65535", err.getvalue())

    def test_saved_notes_survive_a_second_run(self):
        plan = self.plan()
        saved = Path(tempfile.mkdtemp()) / "notes.json"
        from planbrief.blocks import parse
        block_id = [b for b in parse(plan.read_text()) if b.kind == "paragraph"][0].id
        saved.write_text(json.dumps({block_id: ["先量再换"]}), encoding="utf-8")
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            main([str(plan), "--brief", "--save", str(saved)])
        self.assertIn("- 先量再换", out.getvalue())
