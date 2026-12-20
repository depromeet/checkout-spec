#!/usr/bin/env python3
"""main으로 가는 PR의 제목 · 본문이 AGENTS.md「커밋 · PR」형식을 지키는지 본다.

워크플로: .github/workflows/pr-format.yml. 템플릿: .github/PULL_REQUEST_TEMPLATE.md
입력: 환경 변수 PR_TITLE · PR_BODY (또는 --title · --body-file)
출력: 어긴 항목을 한국어로. --markdown 경로를 주면 PR 댓글용 결과를 쓴다. 어긴 게 있으면 종료 코드 1

실행: PR_TITLE='docs: ...' PR_BODY="$(cat body.md)" python3 scripts/check-pr.py
"""

import argparse
import os
import re
import sys

PREFIXES = ("docs: ", "chore: ", "ci: ")
TITLE_MIN, TITLE_MAX = 5, 50
MAX_LINES = 40
SECTIONS = ("핵심 요지", "기능별 변경점", "파트별로 알아야 할 것", "정할 것")
PARTS = ("디자인", "웹", "서버")
RULE = "(AGENTS.md「커밋 · PR」)"

COMMENT_RE = re.compile(r"<!--.*?-->", re.S)
HEADING_RE = re.compile(r"^##\s+(.+?)\s*#*\s*$")
SEPARATOR_RE = re.compile(r"^\|?\s*:?-{3,}:?\s*(\|\s*:?-{3,}:?\s*)*\|?$")
PART_RE = re.compile(r"^[-*]?\s*\**\s*(" + "|".join(PARTS) + r")\s*\**\s*[:：]\s*\**(.*)$")


def strip_comments(body):
    return COMMENT_RE.sub("", body.replace("\r\n", "\n"))


def check_title(title):
    errors = []
    title = title.strip()
    prefix = next((p for p in PREFIXES if title.startswith(p)), None)
    if prefix is None:
        errors.append(f"제목이 `docs: ` · `chore: ` · `ci: ` 중 하나로 시작하지 않는다. 예: `docs: 동의 철회 시 막는 API를 COMMON-03에 맞춤` {RULE}")
        return errors
    rest = title[len(prefix):].strip()
    if not TITLE_MIN <= len(rest) <= TITLE_MAX:
        errors.append(f"제목에서 `{prefix.strip()}` 뒤가 {len(rest)}자다. {TITLE_MIN}~{TITLE_MAX}자로 쓴다 {RULE}")
    if rest.endswith("."):
        errors.append(f"제목 끝의 마침표를 지운다 {RULE}")
    return errors


def split_sections(text):
    """`## 칸 이름` 아래 줄들. 같은 이름이 두 번 나오면 처음 것을 쓴다."""
    sections, current = {}, None
    for line in text.split("\n"):
        m = HEADING_RE.match(line.strip())
        if m:
            current = m.group(1).strip()
            sections.setdefault(current, [])
            if sections[current]:
                current = None  # 중복 칸은 무시
        elif current is not None:
            sections[current].append(line)
    return sections


def is_table_row(line):
    s = line.strip()
    return s.startswith("|") and s.endswith("|") and len(s) > 1


def table_data_rows(lines):
    """구분 줄(| --- |) 아래 행 중 칸에 글자가 있는 행. 머리 행은 세지 않는다."""
    rows, in_body = [], False
    for line in lines:
        s = line.strip()
        if not is_table_row(s):
            in_body = False
            continue
        if SEPARATOR_RE.match(s):
            in_body = True
            continue
        if in_body:
            cells = [c.strip() for c in s.strip("|").split("|")]
            if any(cells):
                rows.append(cells)
    return rows


def has_content(lines):
    """빈 줄 · 빈 `- ` · 빈 표 행 · 표 구분 줄 · 표 머리 행만 있으면 빈 칸이다."""
    if table_data_rows(lines):
        return True
    for i, line in enumerate(lines):
        s = line.strip()
        if not s or re.fullmatch(r"[-*]\s*", s) or re.fullmatch(r"\d+\.\s*", s):
            continue
        if is_table_row(s):
            continue  # 표는 위에서 데이터 행으로만 판단한다
        return True
    return False


def part_values(lines):
    """`디자인:` · `웹:` · `서버:` 줄마다 내용. 줄에 내용이 없으면 바로 아래 들여쓴 줄을 내용으로 본다."""
    values, current = {}, None
    for line in lines:
        m = PART_RE.match(line.strip()) if line and not line[0].isspace() else None
        if m:
            current = m.group(1)
            values.setdefault(current, "")
            values[current] += m.group(2).strip().strip("*").strip()
        elif current is not None and line[:1].isspace() and line.strip():
            values[current] += " " + line.strip().lstrip("-*").strip()
        elif line.strip():
            current = None
    return {k: v.strip() for k, v in values.items()}


def check_body(body):
    errors = []
    text = strip_comments(body or "")

    lines = [line for line in text.split("\n") if line.strip()]
    if len(lines) > MAX_LINES:
        errors.append(f"본문이 {len(lines)}줄이다(빈 줄 · 주석 제외). {MAX_LINES}줄 이내로 줄인다. 바뀐 줄 목록 · 작업 과정은 쓰지 않는다 {RULE}")

    if any("generated with" in line.lower() for line in lines):
        errors.append(f"`Generated with` 서명 줄을 지운다 {RULE}")

    sections = split_sections(text)
    for name in SECTIONS:
        if name not in sections:
            errors.append(f"`## {name}` 칸이 없다. `.github/PULL_REQUEST_TEMPLATE.md`의 네 칸을 모두 쓴다 {RULE}")
            continue
        content = sections[name]
        if name == "기능별 변경점":
            if not table_data_rows(content):
                errors.append(f"`## 기능별 변경점` 표에 내용 있는 행이 없다. 기능 · 전 · 후를 한 행 이상 채운다 {RULE}")
        elif name == "파트별로 알아야 할 것":
            values = part_values(content)
            for part in PARTS:
                if part not in values:
                    errors.append(f"`## 파트별로 알아야 할 것`에 `{part}:` 줄이 없다. 디자인 · 웹 · 서버 세 줄을 모두 쓴다 {RULE}")
                elif not values[part]:
                    errors.append(f"`{part}:` 뒤가 비어 있다. 알아야 할 것을 쓰거나, 없으면 \"없음\"이라고 쓴다 {RULE}")
        elif not has_content(content):
            hint = "없으면 \"없음\"이라고 쓴다" if name == "정할 것" else "이 PR로 달라지는 것을 1~3줄로 쓴다"
            errors.append(f"`## {name}` 칸이 템플릿 그대로 비어 있다. {hint} {RULE}")
    return errors


def check(title, body):
    return check_title(title) + check_body(body)


def markdown(errors):
    if not errors:
        return "✅ **형식 통과**\n"
    out = [f"❌ **형식 실패** · {len(errors)}건", ""]
    out += [f"- {e}" for e in errors]
    out += ["", "제목은 PR 화면 위쪽의 Edit, 본문은 본문 오른쪽 위 `…` → Edit에서 고친다. 고치면 다시 검사한다."]
    return "\n".join(out) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--title", default=os.environ.get("PR_TITLE", ""))
    ap.add_argument("--body-file")
    ap.add_argument("--markdown", help="PR 댓글용 결과를 쓸 경로")
    args = ap.parse_args(argv)

    if args.body_file:
        with open(args.body_file, encoding="utf-8") as f:
            body = f.read()
    else:
        body = os.environ.get("PR_BODY", "")

    errors = check(args.title, body)
    for e in errors:
        print(f"- {e}")
    if not errors:
        print("형식 통과")
    if args.markdown:
        with open(args.markdown, "w", encoding="utf-8") as f:
            f.write(markdown(errors))
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
