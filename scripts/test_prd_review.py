"""scripts/prd-review.py 테스트. 실행: python3 -m unittest discover -s scripts -p 'test_*.py'"""

import importlib.util
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

spec = importlib.util.spec_from_file_location("prd_review", Path(__file__).with_name("prd-review.py"))
pr = importlib.util.module_from_spec(spec)
sys.modules["prd_review"] = pr
spec.loader.exec_module(pr)

FINDING = {
    "kind": "contradiction",
    "severity": "error",
    "changed": {"file": "PRD.md", "line": 420, "quote": "정리 중에는 상세에 들어가지 않는다"},
    "other": {"file": "PRD.md", "line": 455, "quote": "정리 중에도 메모를 쓸 수 있다"},
    "reason": "상세에 못 들어가는데\n메모는 상세에서 쓴다",
    "fix": "INSIGHT-05 메모 줄을 맞춘다",
}
ENV = {"GITHUB_REPOSITORY": "o/r", "HEAD_SHA": "c" * 40, "RUN_URL": "https://run"}


class Report(unittest.TestCase):
    def write(self, d, data):
        p = Path(d) / "r.json"
        p.write_text(data if isinstance(data, str) else json.dumps(data), encoding="utf-8")
        return p

    @mock.patch.dict(os.environ, ENV, clear=True)
    def test_pass(self):
        with tempfile.TemporaryDirectory() as d:
            md = pr.report(self.write(d, {"status": "pass", "findings": []}))
        self.assertTrue(md.startswith(pr.MARKER))
        self.assertIn("✅ **모순 · 확인 필요 없음**", md)

    @mock.patch.dict(os.environ, ENV, clear=True)
    def test_findings_link_both_lines(self):
        q = dict(FINDING, severity="question", kind="oq-answered")
        with tempfile.TemporaryDirectory() as d:
            md = pr.report(self.write(d, {"status": "fail", "findings": [q, FINDING]}))
        self.assertIn("모순 1건, 확인 필요 1건", md)
        self.assertIn(f"https://github.com/o/r/blob/{'c' * 40}/PRD.md#L420", md)
        self.assertIn("#L455", md)
        self.assertLess(md.index("[모순] 다른 줄과 모순"), md.index("[확인 필요] 닫아야 할 OQ"))
        self.assertIn("상세에 못 들어가는데 메모는", md)  # 줄바꿈은 한 줄로

    @mock.patch.dict(os.environ, dict(ENV, REREVIEW="true"), clear=True)
    def test_rereview_says_new(self):
        with tempfile.TemporaryDirectory() as d:
            md = pr.report(self.write(d, {"status": "pass", "findings": []}))
        self.assertIn("(Codex, 다시)", md)
        self.assertIn("새 모순 · 확인 필요 없음", md)

    @mock.patch.dict(os.environ, ENV, clear=True)
    def test_missing_or_broken_result_is_failed(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertIn("검사 못 함", pr.report(Path(d) / "없음.json"))
            self.assertIn("검사 못 함", pr.report(self.write(d, "{")))
            self.assertIn("검사 못 함", pr.report(self.write(d, {"status": "fail", "findings": [dict(FINDING, kind="other")]})))

    @mock.patch.dict(os.environ, ENV, clear=True)
    def test_pending(self):
        md = pr.pending()
        self.assertTrue(md.startswith(pr.MARKER))
        self.assertIn("⏳ **분석 중**", md)
        self.assertIn("[실행 보기](https://run)", md)


class Guard(unittest.TestCase):
    def run_guard(self, result_text):
        with tempfile.TemporaryDirectory() as d:
            auth = Path(d) / "auth.json"
            auth.write_text(json.dumps({"tokens": {"refresh_token": "rt_SECRETSECRETSECRET123", "account_id": "short"}}))
            result = Path(d) / "r.json"
            result.write_text(result_text, encoding="utf-8")
            pr.guard(auth, result)
            return result.exists()

    def test_clean_result_is_kept(self):
        self.assertTrue(self.run_guard('{"status":"pass","findings":[]}'))

    def test_result_with_token_is_removed(self):
        self.assertFalse(self.run_guard('{"reason":"rt_SECRETSECRETSECRET123"}'))

    def test_result_with_token_prefix_is_removed(self):
        self.assertFalse(self.run_guard('{"reason":"rt_SECRETSECRETSE"}'))


if __name__ == "__main__":
    unittest.main()
