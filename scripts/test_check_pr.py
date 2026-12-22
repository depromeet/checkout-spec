"""scripts/check-pr.py 테스트. 실행: python3 -m unittest discover -s scripts -p 'test_*.py'"""

import importlib.util
import sys
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location("check_pr", Path(__file__).with_name("check-pr.py"))
cp = importlib.util.module_from_spec(spec)
sys.modules["check_pr"] = cp
spec.loader.exec_module(cp)

TEMPLATE = (Path(__file__).parent.parent / ".github/PULL_REQUEST_TEMPLATE.md").read_text(encoding="utf-8")

TITLE = "docs: 동의 철회 시 막는 API를 COMMON-03에 맞춤"

BODY = """<!-- 작성 규칙: AGENTS.md「커밋 · PR」 -->
## 핵심 요지
<!-- 1~3줄 -->
- 동의를 철회하면 저장 · 채팅을 막는다

## 기능별 변경점
| 기능 | 전 | 후 |
| --- | --- | --- |
| COMMON-03 동의 철회 | 철회해도 저장된다 | 철회하면 저장을 막는다 |

## 파트별로 알아야 할 것
- 디자인: 없음
- 웹: 철회 뒤 저장 버튼을 숨긴다
- 서버:
  - 철회한 사용자의 저장 요청을 거절한다

## 정할 것
- 없음
"""


def errors_of(title=TITLE, body=BODY):
    return cp.check(title, body)


def replace(old, new, body=BODY):
    assert old in body, old
    return body.replace(old, new)


class Passing(unittest.TestCase):
    def test_example_passes(self):
        self.assertEqual(errors_of(), [])

    def test_bold_part_labels_and_windows_newlines(self):
        body = replace("- 디자인: 없음", "- **디자인**: 없음").replace("\n", "\r\n")
        self.assertEqual(errors_of(body=body), [])

    def test_all_prefixes(self):
        for prefix in ("docs: ", "chore: ", "ci: "):
            with self.subTest(prefix=prefix):
                self.assertEqual(errors_of(title=prefix + "리뷰어를 자동으로 지정함"), [])


class TitleRules(unittest.TestCase):
    def assertFails(self, title, word):
        errors = cp.check_title(title)
        self.assertEqual(len(errors), 1, errors)
        self.assertIn(word, errors[0])

    def test_wrong_prefix(self):
        self.assertFails("feat: 리뷰어를 자동으로 지정함", "시작하지 않는다")
        self.assertFails("docs:리뷰어를 자동으로 지정함", "시작하지 않는다")

    def test_too_short(self):
        self.assertFails("docs: 고침", "5~50자")

    def test_too_long(self):
        self.assertFails("docs: " + "가" * 51, "5~50자")

    def test_length_bounds(self):
        self.assertEqual(cp.check_title("docs: " + "가" * 5), [])
        self.assertEqual(cp.check_title("docs: " + "가" * 50), [])

    def test_trailing_period(self):
        self.assertFails("docs: 리뷰어를 자동으로 지정함.", "마침표")


class BodyRules(unittest.TestCase):
    def assertFails(self, body, *words):
        errors = cp.check_body(body)
        self.assertEqual(len(errors), len(words), errors)
        for e, w in zip(errors, words):
            self.assertIn(w, e)

    def test_template_as_is_fails(self):
        errors = cp.check_body(TEMPLATE)
        self.assertEqual(len(errors), 6, errors)  # 핵심 요지 · 표 · 디자인 · 웹 · 서버 · 정할 것
        joined = "\n".join(errors)
        for word in ("핵심 요지", "기능별 변경점", "`디자인:`", "`웹:`", "`서버:`", "정할 것"):
            self.assertIn(word, joined)

    def test_missing_section(self):
        for name in cp.SECTIONS:
            with self.subTest(section=name):
                errors = cp.check_body(replace(f"## {name}\n", f"## 다른 칸\n"))
                self.assertTrue(any(f"`## {name}` 칸이 없다" in e for e in errors), errors)

    def test_empty_summary(self):
        self.assertFails(replace("- 동의를 철회하면 저장 · 채팅을 막는다", "- "), "`## 핵심 요지` 칸이 템플릿 그대로")

    def test_comment_only_section_is_empty(self):
        self.assertFails(replace("- 없음\n", "<!-- 없으면 없음 -->\n"), "`## 정할 것` 칸이 템플릿 그대로")

    def test_empty_table(self):
        body = replace("| COMMON-03 동의 철회 | 철회해도 저장된다 | 철회하면 저장을 막는다 |", "|  |  |  |")
        self.assertFails(body, "표에 내용 있는 행이 없다")

    def test_table_header_only(self):
        body = replace("| COMMON-03 동의 철회 | 철회해도 저장된다 | 철회하면 저장을 막는다 |\n", "")
        self.assertFails(body, "표에 내용 있는 행이 없다")

    def test_table_replaced_by_list(self):
        body = replace("| 기능 | 전 | 후 |\n| --- | --- | --- |\n| COMMON-03 동의 철회 | 철회해도 저장된다 | 철회하면 저장을 막는다 |", "- COMMON-03 철회하면 저장을 막는다")
        self.assertFails(body, "표에 내용 있는 행이 없다")

    def test_missing_part_line(self):
        self.assertFails(replace("- 디자인: 없음\n", ""), "`디자인:` 줄이 없다")

    def test_empty_part_line(self):
        self.assertFails(replace("- 웹: 철회 뒤 저장 버튼을 숨긴다", "- 웹: "), "`웹:` 뒤가 비어 있다")

    def test_empty_part_without_sub_items(self):
        self.assertFails(replace("  - 철회한 사용자의 저장 요청을 거절한다\n", ""), "`서버:` 뒤가 비어 있다")

    def test_too_many_lines(self):
        extra = "".join(f"- 요지 {i}\n" for i in range(30))
        self.assertFails(replace("- 동의를 철회하면 저장 · 채팅을 막는다\n", extra), "40줄 이내")

    def test_comments_and_blank_lines_not_counted(self):
        body = replace("## 정할 것\n", "<!--\n" + "주석\n" * 50 + "-->\n" + "\n" * 50 + "## 정할 것\n")
        self.assertEqual(cp.check_body(body), [])

    def test_generated_with(self):
        self.assertFails(BODY + "\n🤖 Generated with [Claude Code](https://claude.com/claude-code)\n", "Generated with")

    def test_empty_body(self):
        errors = cp.check_body(None)
        self.assertEqual(len(errors), 4, errors)


class Output(unittest.TestCase):
    def test_markdown_pass(self):
        self.assertIn("형식 통과", cp.markdown([]))

    def test_markdown_fail(self):
        md = cp.markdown(cp.check("feat: x", TEMPLATE))
        self.assertIn("형식 실패", md)
        self.assertIn("다시 검사한다", md)

    def test_main_exit_codes(self):
        import os
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            body, out = os.path.join(d, "body.md"), os.path.join(d, "out.md")
            Path(body).write_text(BODY, encoding="utf-8")
            self.assertEqual(cp.main(["--title", TITLE, "--body-file", body, "--markdown", out]), 0)
            self.assertIn("형식 통과", Path(out).read_text(encoding="utf-8"))
            Path(body).write_text(TEMPLATE, encoding="utf-8")
            self.assertEqual(cp.main(["--title", TITLE, "--body-file", body, "--markdown", out]), 1)


if __name__ == "__main__":
    unittest.main()
