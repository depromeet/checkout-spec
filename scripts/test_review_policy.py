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
# be/ 밖 파일만 바꾼 PR. 파트별 승인 규칙만 본다
PRD = ["PRD.md"]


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
                r = rp.evaluate(GROUPS, author, [], PRD)
                self.assertEqual(r["author_groups"], author_groups)
                self.assertEqual(r["required"], required)
                self.assertEqual(r["missing"], required)
                self.assertFalse(r["passed"])

    def test_author_match_ignores_case(self):
        self.assertEqual(rp.evaluate(GROUPS, "NAHYEON99", [], PRD)["author_groups"], ["server"])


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
                r = rp.evaluate(GROUPS, author, approvals(*approvers), PRD)
                self.assertEqual(r["passed"], passed)
                self.assertEqual(r["missing"], missing)


class LatestReview(unittest.TestCase):
    def test_changes_requested_after_approval_is_not_approval(self):
        reviews = [review(SERVER, "APPROVED", 1), review(DESIGN, "APPROVED", 2), review(SERVER, "CHANGES_REQUESTED", 3)]
        r = rp.evaluate(GROUPS, "devjaeyoon", reviews, PRD)
        self.assertEqual(r["missing"], ["server"])

    def test_approval_after_changes_requested_counts(self):
        reviews = [review(SERVER, "CHANGES_REQUESTED", 1), review(SERVER, "APPROVED", 2), review(DESIGN, "APPROVED", 3)]
        self.assertTrue(rp.evaluate(GROUPS, "devjaeyoon", reviews, PRD)["passed"])

    def test_dismissed_approval_is_not_approval(self):
        reviews = [review(SERVER, "APPROVED", 1), review(DESIGN, "APPROVED", 2), review(SERVER, "DISMISSED", 3)]
        self.assertEqual(rp.evaluate(GROUPS, "devjaeyoon", reviews, PRD)["missing"], ["server"])

    def test_comment_after_approval_keeps_approval(self):
        reviews = [review(SERVER, "APPROVED", 1), review(DESIGN, "APPROVED", 2), review(SERVER, "COMMENTED", 3)]
        self.assertTrue(rp.evaluate(GROUPS, "devjaeyoon", reviews, PRD)["passed"])

    def test_order_by_time_not_list_position(self):
        reviews = [review(SERVER, "CHANGES_REQUESTED", 3), review(SERVER, "APPROVED", 1), review(DESIGN, "APPROVED", 2)]
        self.assertEqual(rp.evaluate(GROUPS, "devjaeyoon", reviews, PRD)["missing"], ["server"])

    def test_author_review_is_ignored(self):
        # 서버 작성자가 자기 PR에 남긴 승인은 세지 않는다 (서버는 원래 필요 없는 그룹이기도 하다)
        r = rp.evaluate(GROUPS, SERVER, approvals(SERVER, FE), PRD)
        self.assertEqual(r["missing"], ["design"])


class BeOwnedByServer(unittest.TestCase):
    """be/는 서버 파트만 고친다. 서버 파트의 PR은 파트별 승인 규칙을 그대로 따른다."""

    def test_non_server_author_touching_be_fails_even_with_all_approvals(self):
        for author in ["devjaeyoon", "jinjin423", OUTSIDER]:
            with self.subTest(author=author):
                r = rp.evaluate(GROUPS, author, approvals(SERVER, FE, DESIGN), ["PRD.md", "be/api-chat.md"])
                self.assertFalse(r["passed"])
                self.assertEqual(r["rule"], "owned-by-server")
                self.assertEqual(r["blocked_paths"], ["be/api-chat.md"])

    def test_server_author_only_be_still_needs_parts(self):
        r = rp.evaluate(GROUPS, "nahyeon99", [], ["be/README.md", "be/api-auth.md"])
        self.assertEqual(r["rule"], "parts")
        self.assertEqual(r["missing"], ["fe", "design"])
        self.assertTrue(rp.evaluate(GROUPS, "SH-Seol", approvals(FE, DESIGN), ["be/api-auth.md"])["passed"])

    def test_server_author_be_and_other_files_needs_parts(self):
        r = rp.evaluate(GROUPS, "nahyeon99", [], ["be/api-auth.md", "PRD.md"])
        self.assertEqual(r["rule"], "parts")
        self.assertEqual(r["missing"], ["fe", "design"])
        self.assertTrue(rp.evaluate(GROUPS, "nahyeon99", approvals(FE, DESIGN), ["be/api-auth.md", "PRD.md"])["passed"])

    def test_moving_file_out_of_be_counts_as_touching_be(self):
        # 이름 바꾸기는 바꾸기 전 경로도 넘어온다
        r = rp.evaluate(GROUPS, "devjaeyoon", approvals(SERVER, DESIGN), ["docs/api-auth.md", "be/api-auth.md"])
        self.assertFalse(r["passed"])

    def test_similar_prefix_is_not_be(self):
        r = rp.evaluate(GROUPS, "devjaeyoon", approvals(SERVER, DESIGN), ["bed/x.md", "ux-writing/be/x.md"])
        self.assertTrue(r["passed"])

    def test_no_files_uses_parts_rule(self):
        r = rp.evaluate(GROUPS, "nahyeon99", [], [])
        self.assertEqual(r["rule"], "parts")
        self.assertFalse(r["passed"])


class Summary(unittest.TestCase):
    def test_blocked_line(self):
        r = rp.evaluate(GROUPS, "devjaeyoon", [], ["be/api-chat.md"])
        text = rp.summary(r, "devjaeyoon")
        self.assertIn("실패. 작성자 그룹: fe / be/는 서버 파트만 고친다", text)
        self.assertIn("- `be/api-chat.md`", text)


    def test_failure_line(self):
        r = rp.evaluate(GROUPS, "devjaeyoon", approvals(SERVER), PRD)
        self.assertIn("작성자 그룹: fe / 빠진 그룹: design", rp.summary(r, "devjaeyoon"))

    def test_failure_line_outside_author(self):
        r = rp.evaluate(GROUPS, OUTSIDER, [], PRD)
        self.assertIn("작성자 그룹: 없음 / 빠진 그룹: server, fe, design", rp.summary(r, OUTSIDER))

    def test_pass_line(self):
        r = rp.evaluate(GROUPS, "nahyeon99", approvals(FE, DESIGN), PRD)
        self.assertIn("통과. 작성자 그룹: server", rp.summary(r, "nahyeon99"))


if __name__ == "__main__":
    unittest.main()
