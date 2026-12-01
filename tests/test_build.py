"""Tests for explain-flow/scripts/build.py. Run: python -m unittest discover -s tests"""
import copy
import importlib.util
import json
import pathlib
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
BUILD = ROOT / "explain-flow" / "scripts" / "build.py"
EXAMPLE = ROOT / "examples" / "welcome-email"
APP = EXAMPLE / "app"

spec = importlib.util.spec_from_file_location("build", BUILD)
build = importlib.util.module_from_spec(spec)
spec.loader.exec_module(build)


def example():
    return json.loads((EXAMPLE / "welcome-email.json").read_text(encoding="utf-8"))


class ValidateTests(unittest.TestCase):
    def assertError(self, data, fragment):
        errs = build.validate(data)
        self.assertTrue(any(fragment in e for e in errs), f"no error containing {fragment!r} in {errs}")

    def test_example_is_valid(self):
        self.assertEqual(build.validate(example()), [])

    def test_too_few_steps(self):
        d = example()
        d["steps"] = d["steps"][:4]
        self.assertError(d, "use 5-12 steps")

    def test_too_many_steps(self):
        d = example()
        d["steps"] = d["steps"] * 3
        self.assertError(d, "use 5-12 steps")

    def test_grid_limits(self):
        d = example()
        d["nodes"][0]["col"] = 5
        d["nodes"][1]["row"] = 3
        errs = build.validate(d)
        self.assertTrue(any("col must be" in e for e in errs))
        self.assertTrue(any("row must be" in e for e in errs))

    def test_shared_cell(self):
        d = example()
        d["nodes"][1]["col"], d["nodes"][1]["row"] = d["nodes"][0]["col"], d["nodes"][0]["row"]
        self.assertError(d, "share the same col/row cell")

    def test_self_edge(self):
        d = example()
        d["edges"].append({"from": "worker", "to": "worker"})
        self.assertError(d, "points a node at itself")

    def test_gap_needs_fix(self):
        d = example()
        f = next(f for s in d["steps"] for f in s["failures"] if f["status"] == "gap")
        del f["fix"]
        self.assertError(d, "needs a 'fix'")

    def test_handled_needs_no_fix(self):
        d = example()
        for s in d["steps"]:
            for f in s["failures"]:
                if f["status"] == "handled":
                    f.pop("fix", None)
        self.assertEqual(build.validate(d), [])

    def test_big_picture_required(self):
        d = example()
        del d["bigPicture"]
        self.assertError(d, "missing top-level 'bigPicture'")

    def test_glossary_entry(self):
        d = example()
        d["glossary"].append({"term": "X"})
        self.assertError(d, "needs 'term' and 'def'")

    def test_takeaway_count(self):
        d = example()
        d["takeaways"] = ["only one"]
        self.assertError(d, "use 3-6 takeaways")

    def test_quiz_answer_range(self):
        d = example()
        d["steps"][0]["quiz"]["answer"] = 9
        self.assertError(d, "quiz answer index out of range")

    def test_bad_lines_format(self):
        d = example()
        d["steps"][0]["code"]["lines"] = "7-4"
        self.assertError(d, "must look like")

    def test_reports_every_problem(self):
        d = example()
        d["nodes"][0]["col"] = 9
        d["steps"][0]["quiz"]["answer"] = 9
        self.assertGreaterEqual(len(build.validate(d)), 2)


class VerifyCodeTests(unittest.TestCase):
    def test_example_snippets_match(self):
        self.assertEqual(build.verify_code(example(), APP), [])

    def test_missing_file(self):
        d = example()
        d["steps"][0]["code"]["file"] = "nope.py"
        self.assertIn("file not found", build.verify_code(d, APP)[0])

    def test_path_outside_repo(self):
        d = example()
        d["steps"][0]["code"]["file"] = "../welcome-email.json"
        self.assertIn("outside --repo", build.verify_code(d, APP)[0])

    def test_lines_past_end(self):
        d = example()
        d["steps"][0]["code"]["lines"] = "4-900"
        self.assertIn("past the end", build.verify_code(d, APP)[0])

    def test_invented_line(self):
        d = example()
        d["steps"][0]["code"]["snippet"] += "\n    send_sms(email)"
        self.assertIn("snippet line not found", build.verify_code(d, APP)[0])

    def test_wrong_line_range(self):
        d = example()
        d["steps"][0]["code"]["lines"] = "14-18"  # snippet really is at 4-7
        self.assertIn("snippet line not found", build.verify_code(d, APP)[0])

    def test_lines_out_of_order(self):
        d = example()
        code = d["steps"][0]["code"]
        code["snippet"] = "\n".join(reversed(code["snippet"].splitlines()))
        self.assertIn("snippet line not found", build.verify_code(d, APP)[0])

    def test_elision_and_indent_are_ignored(self):
        d = example()
        code = d["steps"][1]["code"]
        code["snippet"] = "        with db:\n  # ...\n        return user_id"
        self.assertEqual(build.verify_code(d, APP), [])


class CliTests(unittest.TestCase):
    def run_build(self, data, *extra):
        with tempfile.TemporaryDirectory() as tmp:
            src = pathlib.Path(tmp) / "flow.json"
            src.write_text(json.dumps(data), encoding="utf-8")
            out = pathlib.Path(tmp) / "out" / "flow.html"
            r = subprocess.run([sys.executable, str(BUILD), str(src), str(out), *extra],
                               capture_output=True, text=True)
            return r, (out.read_text(encoding="utf-8") if out.exists() else None)

    def test_builds_html(self):
        r, page = self.run_build(example(), "--repo", str(APP))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("code checked against --repo", r.stdout)
        self.assertNotIn("__FLOW_DATA__", page)
        self.assertIn("How a welcome email gets sent", page)

    def test_script_tag_in_data_is_escaped(self):
        d = example()
        d["steps"][0]["plain"] += " </script><b>x</b>"
        r, page = self.run_build(d)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotIn("</script><b>", page)

    def test_invalid_data_writes_nothing(self):
        d = copy.deepcopy(example())
        d["steps"] = d["steps"][:2]
        r, page = self.run_build(d)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("use 5-12 steps", r.stderr)
        self.assertIsNone(page)

    def test_committed_example_is_up_to_date(self):
        r, page = self.run_build(example(), "--repo", str(APP))
        committed = (EXAMPLE / "welcome-email.html").read_text(encoding="utf-8")
        self.assertEqual(page, committed, "rebuild examples/welcome-email/welcome-email.html")


if __name__ == "__main__":
    unittest.main()
