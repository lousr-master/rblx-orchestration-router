import json
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

import orchestrate as orch  # noqa: E402


class FailureKindTests(unittest.TestCase):
    def test_failure_is_ordinary_text(self):
        f = orch.fail("check", "Selene (lint): boom")
        self.assertIsInstance(f, str)
        self.assertEqual(f, "Selene (lint): boom")
        self.assertEqual(json.loads(json.dumps([f])), ["Selene (lint): boom"])
        self.assertEqual("; ".join([f]), "Selene (lint): boom")

    def test_tag_marks_only_untagged_entries(self):
        tagged = orch.fail("build", "Studio build NOT run.")
        out = orch.tag("check", ["a", tagged, ""])
        self.assertEqual(orch.failure_kinds(out), ["check", "build", "check"])
        self.assertEqual(out, ["a", "Studio build NOT run.", ""])

    def test_parse_response_marks_missing_blocks_as_format(self):
        _files, _summary, problems = orch.parse_response("no blocks here", ["src/a.luau"])
        self.assertEqual(orch.failure_kinds(problems), ["format"])
        self.assertIn("Missing required file blocks", problems[0])

    def test_supervisor_is_skipped_only_for_format_alone(self):
        fmt = orch.fail("format", "Missing required file blocks: src/a.luau")
        self.assertIn("format", orch.supervisor_skip_reason([fmt], wrote_files=True))
        self.assertEqual(orch.supervisor_skip_reason([fmt, orch.fail("check", "Selene")],
                                                     wrote_files=True), "")
        self.assertEqual(orch.supervisor_skip_reason([orch.fail("playtest", "PIPELINE_FAIL: x")],
                                                     wrote_files=True), "")
        self.assertEqual(orch.supervisor_skip_reason([orch.fail("build", "BUILD_FAIL: x")],
                                                     wrote_files=True), "")

    def test_a_reply_with_no_files_never_skips(self):
        fmt = orch.fail("format", "Missing required file blocks: src/a.luau")
        self.assertEqual(orch.supervisor_skip_reason([fmt], wrote_files=False), "")

    def test_untagged_errors_never_skip(self):
        self.assertEqual(orch.supervisor_skip_reason(["an old plain string"], wrote_files=True), "")
        self.assertEqual(orch.supervisor_skip_reason([], wrote_files=True), "")


if __name__ == "__main__":
    unittest.main()
