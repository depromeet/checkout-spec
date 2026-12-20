"""scripts/review-policy.py 테스트. 실행: python3 -m unittest discover -s scripts -p 'test_*.py'"""

import importlib.util
import sys
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location("review_policy", Path(__file__).with_name("review-policy.py"))
rp = importlib.util.module_from_spec(spec)
sys.modules["review_policy"] = rp
spec.loader.exec_module(rp)

GROUPS = rp.parse_groups((Path(__file__).parent.parent / ".github/review-groups.yml").read_text(encoding="utf-8"))

# 그룹마다 승인자로 쓸 사람 하나
SERVER, FE, DESIGN = "SH-Seol", "sikkzz", "WookGyeong"
OUTSIDER = "someone-else"


def review(login, state, t):
    return {"id": t, "user": {"login": login}, "state": state, "submitted_at": f"2026-12-20T00:00:{t:02d}Z"}


def approvals(*logins):
    return [review(u, "APPROVED", i) for i, u in enumerate(logins)]


class GroupsFile(unittest.TestCase):
    def test_reads_three_groups(self):
        self.assertEqual(list(GROUPS), ["server", "fe", "design"])
        self.assertEqual(GROUPS["server"], ["nahyeon99", "SH-Seol"])
        self.assertEqual(len(GROUPS["fe"]), 3)
        self.assertEqual(len(GROUPS["design"]), 3)

    def test_rejects_broken_file(self):
        with self.assertRaises(ValueError):
            rp.parse_groups("server:\n  nahyeon99\n")
        with self.assertRaises(ValueError):
            rp.parse_groups("server:\nfe:\n  - sikkzz\n")


class RequiredGroupsByAuthor(unittest.TestCase):
    """작성자 그룹별 필요한 그룹."""

    CASES = [
        ("devjaeyoon", ["fe"], ["server", "design"]),  # 웹
        ("jinjin423", ["design"], ["server", "fe"]),  # 디자인
        ("nahyeon99", ["server"], ["fe", "design"]),  # 서버
        (OUTSIDER, [], ["server", "fe", "design"]),  # 그룹 밖
    ]

    def test_required(self):
        for author, author_groups, required in self.CASES:
            with self.subTest(author=author):
                r = rp.evaluate(GROUPS, author, [])
                self.assertEqual(r["author_groups"], author_groups)
                self.assertEqual(r["required"], required)
                self.assertEqual(r["missing"], required)
                self.assertFalse(r["passed"])

    def test_author_match_ignores_case(self):
        self.assertEqual(rp.evaluate(GROUPS, "NAHYEON99", [])["author_groups"], ["server"])


class PassFail(unittest.TestCase):
    """(작성자, 승인한 사람들) → 통과 여부, 빠진 그룹."""

    CASES = [
        # 웹 작성자: 서버 + 디자인 필요
        ("devjaeyoon", [SERVER, DESIGN], True, []),
        ("devjaeyoon", [SERVER], False, ["design"]),
        ("devjaeyoon", [DESIGN, "dododokk"], False, ["server"]),  # 같은 웹 승인은 대신하지 않는다
        # 디자인 작성자: 서버 + 웹 필요
        ("jinjin423", [SERVER, FE], True, []),
        ("jinjin423", [FE, "Hyunyoung00"], False, ["server"]),
        # 서버 작성자: 웹 + 디자인 필요
        ("nahyeon99", [FE, DESIGN], True, []),
        ("nahyeon99", [FE, SERVER], False, ["design"]),
        # 그룹 밖 작성자: 세 그룹 모두 필요
        (OUTSIDER, [SERVER, FE, DESIGN], True, []),
        (OUTSIDER, [SERVER, FE], False, ["design"]),
        (OUTSIDER, [], False, ["server", "fe", "design"]),
    ]

    def test_cases(self):
        for author, approvers, passed, missing in self.CASES:
            with self.subTest(author=author, approvers=approvers):
                r = rp.evaluate(GROUPS, author, approvals(*approvers))
                self.assertEqual(r["passed"], passed)
                self.assertEqual(r["missing"], missing)


class LatestReview(unittest.TestCase):
    def test_changes_requested_after_approval_is_not_approval(self):
        reviews = [review(SERVER, "APPROVED", 1), review(DESIGN, "APPROVED", 2), review(SERVER, "CHANGES_REQUESTED", 3)]
        r = rp.evaluate(GROUPS, "devjaeyoon", reviews)
        self.assertEqual(r["missing"], ["server"])

    def test_approval_after_changes_requested_counts(self):
        reviews = [review(SERVER, "CHANGES_REQUESTED", 1), review(SERVER, "APPROVED", 2), review(DESIGN, "APPROVED", 3)]
        self.assertTrue(rp.evaluate(GROUPS, "devjaeyoon", reviews)["passed"])

    def test_dismissed_approval_is_not_approval(self):
        reviews = [review(SERVER, "APPROVED", 1), review(DESIGN, "APPROVED", 2), review(SERVER, "DISMISSED", 3)]
        self.assertEqual(rp.evaluate(GROUPS, "devjaeyoon", reviews)["missing"], ["server"])

    def test_comment_after_approval_keeps_approval(self):
        reviews = [review(SERVER, "APPROVED", 1), review(DESIGN, "APPROVED", 2), review(SERVER, "COMMENTED", 3)]
        self.assertTrue(rp.evaluate(GROUPS, "devjaeyoon", reviews)["passed"])

    def test_order_by_time_not_list_position(self):
        reviews = [review(SERVER, "CHANGES_REQUESTED", 3), review(SERVER, "APPROVED", 1), review(DESIGN, "APPROVED", 2)]
        self.assertEqual(rp.evaluate(GROUPS, "devjaeyoon", reviews)["missing"], ["server"])

    def test_author_review_is_ignored(self):
        # 서버 작성자가 자기 PR에 남긴 승인은 세지 않는다 (서버는 원래 필요 없는 그룹이기도 하다)
        r = rp.evaluate(GROUPS, SERVER, approvals(SERVER, FE))
        self.assertEqual(r["missing"], ["design"])


class Summary(unittest.TestCase):
    def test_failure_line(self):
        r = rp.evaluate(GROUPS, "devjaeyoon", approvals(SERVER))
        self.assertIn("작성자 그룹: fe / 빠진 그룹: design", rp.summary(r, "devjaeyoon"))

    def test_failure_line_outside_author(self):
        r = rp.evaluate(GROUPS, OUTSIDER, [])
        self.assertIn("작성자 그룹: 없음 / 빠진 그룹: server, fe, design", rp.summary(r, OUTSIDER))

    def test_pass_line(self):
        r = rp.evaluate(GROUPS, "nahyeon99", approvals(FE, DESIGN))
        self.assertIn("통과. 작성자 그룹: server", rp.summary(r, "nahyeon99"))


if __name__ == "__main__":
    unittest.main()
