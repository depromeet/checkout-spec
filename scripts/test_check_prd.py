"""scripts/check-prd.py 테스트. 실행: python3 -m unittest discover -s scripts -p 'test_*.py'"""

import importlib.util
import sys
import tempfile
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location("check_prd", Path(__file__).with_name("check-prd.py"))
cp = importlib.util.module_from_spec(spec)
sys.modules["check_prd"] = cp
spec.loader.exec_module(cp)

PRD = """# PRD

## 3. 기능 목록

| ID | 기능 | 도메인 | 상태 |
|---|---|---|---|
| IMPORT-01 | 링크 저장 | 가져오기 | 확정 |
| IMPORT-02 | 지원 링크 | 가져오기 | 확정 · 시작 시점 결정 필요 |
| CHAT-01 | 찾기 | 채팅 | 결정 필요 |

| 도메인 | 확정 | 결정 필요 | 채워야 할 칸 |
|---|---|---|---|
| 가져오기 | 2 | 0 | — |
| 채팅 | 0 | 1 | — |

## 4. 기능 상세

### 4-1. 가져오기

#### 요구사항

- **IMPORT-01** 링크 하나로 저장한다
  - 메모는 OQ-46 참고
- **IMPORT-02** 유튜브 · 블로그
  - 시작 시점 저장 · `결정 필요`

#### 결정 기록

- **IMPORT-01**
  - 12/2 확정: OQ-26 닫음 (회의)
  - 12/3 논의: OQ-30 이야기

### 4-4. 채팅

#### 요구사항

- **CHAT-01** 저장물 안에서 찾기 · `결정 필요`

## 5. 범위 밖

| ID | 항목 | 이유 |
|---|---|---|
| CHAT-03 | 이어 묻기 | 프리런칭에서 뺌 (11/30) |

## 6. 열린 질문

| ID | 질문 | 담당 | 기한 |
|---|---|---|---|
| OQ-46 | 저장 시트 | 디자인 | |
| OQ-48 | 카드 순서 | 디자인 | |

## 7. 용어
"""


def check(text):
    return [x.message for x in cp.check_prd(cp.parse(text))]


def edit(old, new, text=PRD):
    assert text.count(old) == 1, old
    return text.replace(old, new)


class WholeDocument(unittest.TestCase):
    def test_valid_prd_passes(self):
        self.assertEqual(check(PRD), [])

    def test_date_after_status_on_requirement_line_fails(self):
        bad = edit("- **CHAT-01** 저장물 안에서 찾기 · `결정 필요`", "- **CHAT-01** 저장물 안에서 찾기 · `결정 필요` (11/30)")
        self.assertTrue(any("상태 뒤 날짜" in m for m in check(bad)))

    def test_confirmed_mark_fails(self):
        bad = edit("- **IMPORT-01** 링크 하나로 저장한다", "- **IMPORT-01** 링크 하나로 저장한다 · 확정 (12/2)")
        self.assertTrue(any("확정 표시" in m for m in check(bad)))
        bad = edit("- **IMPORT-01** 링크 하나로 저장한다", "- **IMPORT-01** 링크 하나로 저장한다 · 확정")
        self.assertTrue(any("확정 표시" in m for m in check(bad)))

    def test_date_after_status_on_sub_line_fails(self):
        bad = edit("  - 시작 시점 저장 · `결정 필요`", "  - 시작 시점 저장 · `결정 필요` (12/2)")
        self.assertTrue(any("상태 뒤 날짜" in m for m in check(bad)))

    def test_plain_need_mark_fails(self):
        bad = edit("  - 시작 시점 저장 · `결정 필요`", "  - 시작 시점 저장 · 결정 필요")
        self.assertTrue(any("백틱으로 감싼다" in m for m in check(bad)))

    def test_old_discuss_mark_fails(self):
        bad = edit("  - 시작 시점 저장 · `결정 필요`", "  - 시작 시점 저장 · 논의")
        self.assertTrue(any("`· 논의`는 쓰지 않는다" in m for m in check(bad)))

    def test_status_and_date_in_decision_log_pass(self):
        # 결정 기록의 "12/2 확정: …" 줄은 본문이 아니라 지적하지 않는다.
        self.assertFalse(any("상태 뒤 날짜" in m or "확정 표시" in m for m in check(PRD)))

    def test_requirement_line_without_mark_is_confirmed(self):
        bad = edit("| IMPORT-01 | 링크 저장 | 가져오기 | 확정 |", "| IMPORT-01 | 링크 저장 | 가져오기 | 결정 필요 |")
        bad = edit("| 가져오기 | 2 | 0 | — |", "| 가져오기 | 1 | 1 | — |", bad)
        self.assertTrue(any("IMPORT-01 상태가 4절은 `확정`" in m for m in check(bad)))

    def test_status_differs_between_section_3_and_4(self):
        bad = edit("- **CHAT-01** 저장물 안에서 찾기 · `결정 필요`", "- **CHAT-01** 저장물 안에서 찾기")
        self.assertTrue(any("CHAT-01 상태가 4절은 `확정`" in m for m in check(bad)))

    def test_status_suffix_in_section_3_is_ignored(self):
        # IMPORT-02 는 3절이 "확정 · 시작 시점 결정 필요", 4절 ID 줄은 표시가 없어 확정이라 같다.
        self.assertFalse(any("IMPORT-02" in m for m in check(PRD)))

    def test_id_only_in_section_3(self):
        bad = edit("| CHAT-01 | 찾기 | 채팅 | 결정 필요 |\n", "| CHAT-01 | 찾기 | 채팅 | 결정 필요 |\n| CHAT-02 | 답변 | 채팅 | 결정 필요 |\n")
        self.assertTrue(any("CHAT-02가 3절 기능 목록에는 있는데" in m for m in check(bad)))

    def test_id_only_in_section_4(self):
        bad = edit("- **IMPORT-02** 유튜브", "- **IMPORT-05** 썸네일\n- **IMPORT-02** 유튜브")
        self.assertTrue(any("IMPORT-05가 4절 요구사항에는 있는데" in m for m in check(bad)))

    def test_duplicate_requirement_id(self):
        bad = edit("- **IMPORT-02** 유튜브", "- **IMPORT-01** 다시\n- **IMPORT-02** 유튜브")
        self.assertTrue(any("IMPORT-01가 4절에 두 번" in m for m in check(bad)))

    def test_readiness_count_mismatch(self):
        bad = edit("| 채팅 | 0 | 1 | — |", "| 채팅 | 1 | 0 | — |")
        self.assertTrue(any("`채팅` 준비 상태 개수" in m for m in check(bad)))

    def test_deferred_mark_in_body_fails(self):
        bad = edit("  - 시작 시점 저장 · `결정 필요`", "  - 시작 시점 저장 · 보류")
        self.assertTrue(any("`· 보류`" in m for m in check(bad)))

    def test_id_in_both_section_3_and_5_fails(self):
        bad = edit("| CHAT-03 | 이어 묻기 |", "| CHAT-01 | 이어 묻기 |")
        self.assertTrue(any("CHAT-01가 5절 범위 밖에도 있고" in m for m in check(bad)))

    def test_reference_to_closed_oq(self):
        bad = edit("메모는 OQ-46 참고", "메모는 OQ-26 참고")
        self.assertTrue(any("OQ-26를 가리키는데" in m for m in check(bad)))

    def test_closed_oq_in_decision_log_is_allowed(self):
        # 결정 기록의 OQ-26 · OQ-30 은 6절 표에 없어도 지적하지 않는다.
        self.assertFalse(any("OQ-26" in m or "OQ-30" in m for m in check(PRD)))


class Structure(unittest.TestCase):
    def test_missing_section_is_an_error(self):
        with self.assertRaises(cp.StructureError):
            cp.parse(edit("## 6. 열린 질문", "## 6. 질문 모음").replace("| ID | 질문", "| 번호 | 질문"))

    def test_renamed_section_heading_is_an_error(self):
        with self.assertRaises(cp.StructureError):
            cp.parse(edit("## 5. 범위 밖", "### 5. 범위 밖"))

    def test_missing_feature_table_is_an_error(self):
        with self.assertRaises(cp.StructureError):
            cp.parse(PRD.replace("| IMPORT-", "| IMP-").replace("| CHAT-", "| CH-"))

    def test_no_requirement_lines_is_an_error(self):
        with self.assertRaises(cp.StructureError):
            cp.parse(PRD.replace("- **IMPORT-0", "* **IMPORT-0").replace("- **CHAT-0", "* **CHAT-0"))


class Diff(unittest.TestCase):
    def diff(self, head):
        return [x.message for x in cp.check_diff(PRD, cp.parse(head))]

    def test_unchanged_passes(self):
        self.assertEqual(self.diff(PRD), [])

    def test_oq_removed_without_close_record(self):
        head = edit("| OQ-48 | 카드 순서 | 디자인 | |\n", "")
        self.assertTrue(any("OQ-48를 지웠는데" in m for m in self.diff(head)))

    def test_oq_removed_with_close_record(self):
        head = edit("| OQ-48 | 카드 순서 | 디자인 | |\n", "")
        head = edit("  - 12/3 논의: OQ-30 이야기", "  - 12/3 논의: OQ-30 이야기\n  - 12/10 확정: 카드 순서는 최근순. OQ-48 닫음 (디자인 답변)", head)
        self.assertEqual(self.diff(head), [])

    def test_existing_close_record_does_not_count(self):
        # 이번 변경에서 더한 줄에 닫음 기록이 있어야 한다. 예전 줄의 "OQ-26 닫음"으로는 통과하지 않는다.
        base = edit("| OQ-48 | 카드 순서 | 디자인 | |", "| OQ-48 | 카드 순서 | 디자인 | |\n| OQ-26 | 한도 | 서버 | |")
        msgs = [x.message for x in cp.check_diff(base, cp.parse(PRD))]
        self.assertTrue(any("OQ-26를 지웠는데" in m for m in msgs))

    def test_reused_oq_number(self):
        head = edit("| OQ-48 | 카드 순서 | 디자인 | |", "| OQ-48 | 카드 순서 | 디자인 | |\n| OQ-30 | 새 질문 | 서버 | |")
        self.assertTrue(any("OQ-30는 전에 쓴 OQ 번호" in m for m in self.diff(head)))

    def test_new_oq_number_passes(self):
        head = edit("| OQ-48 | 카드 순서 | 디자인 | |", "| OQ-48 | 카드 순서 | 디자인 | |\n| OQ-52 | 새 질문 | 서버 | |")
        self.assertEqual(self.diff(head), [])

    def test_requirement_id_moved_to_section_5_passes(self):
        head = edit("| IMPORT-02 | 지원 링크 | 가져오기 | 확정 · 시작 시점 결정 필요 |\n", "")
        head = edit("| 가져오기 | 2 | 0 | — |", "| 가져오기 | 1 | 0 | — |", head)
        head = edit("- **IMPORT-02** 유튜브 · 블로그\n  - 시작 시점 저장 · `결정 필요`\n", "", head)
        head = edit("| CHAT-03 | 이어 묻기 | 프리런칭에서 뺌 (11/30) |", "| CHAT-03 | 이어 묻기 | 프리런칭에서 뺌 (11/30) |\n| IMPORT-02 | 지원 링크 | 다음 단계로 (12/14) |", head)
        self.assertFalse(any("IMPORT-02가 사라졌다" in m for m in self.diff(head)))
        self.assertEqual(check(head), [])

    def test_requirement_id_removed(self):
        head = edit("| IMPORT-02 | 지원 링크 | 가져오기 | 확정 · 시작 시점 결정 필요 |\n", "")
        head = edit("- **IMPORT-02** 유튜브 · 블로그\n  - 시작 시점 저장 · `결정 필요`\n", "", head)
        self.assertTrue(any("IMPORT-02가 사라졌다" in m for m in self.diff(head)))


class BeFolder(unittest.TestCase):
    def run_be(self, text):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "be").mkdir()
            (Path(d) / "be" / "api.md").write_text(text, encoding="utf-8")
            return [x.message for x in cp.check_be(Path(d), cp.parse(PRD))]

    def test_unknown_requirement_id(self):
        self.assertTrue(any("CHAT-09는 PRD에 없는" in m for m in self.run_be("근거: PRD CHAT-09\n")))

    def test_known_id_and_closed_oq_pass(self):
        self.assertEqual(self.run_be("근거: PRD IMPORT-01. 예전 질문 OQ-26 결론\n"), [])


class Report(unittest.TestCase):
    def test_pass_message(self):
        self.assertIn("✅ **형식 검사 통과**", cp.markdown([], "a" * 40, "o/r"))

    def test_findings_link_to_commit_line(self):
        md = cp.markdown([cp.Finding("PRD.md", 12, "틀림")], "b" * 40, "o/r")
        self.assertIn("❌ **형식 검사 1건**", md)
        self.assertIn(f"https://github.com/o/r/blob/{'b' * 40}/PRD.md#L12", md)


if __name__ == "__main__":
    unittest.main()
