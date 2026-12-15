#!/usr/bin/env python3
"""PRD.md 와 be/*.md 가 AGENTS.md 의 형식 규칙을 지키는지 본다.

.github/workflows/prd-check.yml 이 실행한다. 규칙과 이유는 .github/checks.md 에 있다.

사용:
  python3 scripts/check-prd.py [--root 레포 폴더] [--base 비교할 커밋] [--markdown 결과 파일]

  --base     주면 그 커밋의 PRD.md 와 비교하는 검사(OQ 닫음 기록, ID 삭제 · 재사용)도 한다.
  --markdown 주면 PR 댓글용 결과를 그 파일에 쓴다.

종료 코드: 0 통과, 1 지적 있음, 2 PRD 구조를 읽지 못함(검사하지 못함).
GitHub Actions 에서 돌면 지적마다 ::error 주석을 남겨 PR 의 Files 탭에 표시한다.
"""

from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

STATUSES = ("확정", "결정 필요")
REQ_ID = r"(?:IMPORT|PROCESS|INSIGHT|CHAT|COMMON)-\d+"
OQ_ID = r"OQ-\d+"
REQ_LINE = re.compile(rf"^- \*\*({REQ_ID})\*\* ")
# 확정은 표시하지 않는다. 결정 필요만 줄 끝에 단다. 날짜는 결정 기록에만 쓴다. 보류는 5절로 옮긴다.
REQ_OPEN_STATUS = re.compile(r" · `(결정 필요)`$")
# 백틱 없이 쓴 결정 필요 표시
PLAIN_NEED_MARK = re.compile(r" · 결정 필요(\s*$|\s*\|)")
# 본문에 남은 보류 표시. 보류한 기능 · 내용은 5절 범위 밖에만 둔다
DEFERRED_MARK = re.compile(r" · 보류(\s*$|\s*\||\. )")
OUT_OF_SCOPE_ID = re.compile(rf"^\| ({REQ_ID}) \|")
# 본문 줄 끝의 상태 표시 뒤 날짜(`· 결정 필요 (12/2)`), 또는 확정 표시(`· 확정`, `· 확정 (12/2)`)
STATUS_WITH_DATE = re.compile(r" · `?(확정|결정 필요|논의|보류)`? \(\d{1,2}/\d{1,2}\)")
# 쓰지 않는 옛 상태 표시
OLD_DISCUSS_MARK = re.compile(r" · 논의(\s*$|\s*\||\. )")
CONFIRMED_MARK = re.compile(r" · 확정\s*$")
FEATURE_ROW = re.compile(rf"^\| ({REQ_ID}) \|([^|]*)\|([^|]*)\|([^|]*)\|\s*$")
READINESS_HEADER = re.compile(r"^\| 도메인 \| 확정 \| 결정 필요 \|")
READINESS_ROW = re.compile(r"^\| ([^|]+?) \| (\d+) \| (\d+) \|")
OQ_ROW = re.compile(rf"^\| ({OQ_ID}) \|")


class StructureError(Exception):
    """PRD 의 구조(절 · 표)를 찾지 못했다. 형식이 바뀌어 검사할 줄이 0개인 채로 통과하지 않게 한다."""


@dataclass
class Finding:
    file: str
    line: int | None
    message: str


@dataclass
class Prd:
    lines: list[str]
    sections: dict[str, tuple[int, int]]  # 절 번호 -> (제목 줄 번호, 다음 절 제목 줄 번호), 1부터 센다
    features: dict[str, tuple[int, str, str]] = field(default_factory=dict)  # ID -> (줄, 도메인, 상태)
    readiness: dict[str, tuple[int, Counter]] = field(default_factory=dict)  # 도메인 -> (줄, 개수)
    requirements: list[tuple[int, str, str | None]] = field(default_factory=list)  # (줄, ID, 상태 또는 None)
    out_of_scope: str = ""
    open_oqs: dict[str, int] = field(default_factory=dict)  # OQ ID -> 줄
    log_lines: set[int] = field(default_factory=set)  # 결정 기록 안의 줄
    marked_lines: list[int] = field(default_factory=list)  # 결정 기록 밖에서 확정 표시나 상태 뒤 날짜를 단 줄
    old_marks: list[int] = field(default_factory=list)  # 결정 기록 밖에서 쓰지 않는 `· 논의`를 단 줄
    deferred_marks: list[int] = field(default_factory=list)  # 결정 기록 밖에서 `· 보류`를 단 줄
    plain_need_marks: list[int] = field(default_factory=list)  # 백틱 없이 `· 결정 필요`를 단 줄
    out_of_scope_ids: set[str] = field(default_factory=set)  # 5절 표 ID 칸의 요구사항 ID


def parse(text: str, strict: bool = True) -> Prd:
    # strict=False 는 --base 쪽 PRD 를 읽을 때 쓴다. 표기 규칙이 바뀐 직후에는 옛 PRD 의 준비 상태 표 모양이 달라서,
    # 비교에 필요한 ID · OQ 만 읽고 준비 상태 표는 없어도 넘어간다.
    lines = text.splitlines()
    heads = [(i, m.group(1)) for i, l in enumerate(lines, 1) if (m := re.match(r"^## (\d+)\. ", l))]
    sections = {}
    for n, (start, num) in enumerate(heads):
        end = heads[n + 1][0] if n + 1 < len(heads) else len(lines) + 1
        sections[num] = (start, end)
    for need in ("3", "4", "5", "6"):
        if need not in sections:
            raise StructureError(f"`## {need}.` 절을 찾지 못했다")
    prd = Prd(lines=lines, sections=sections)

    def body(num):
        start, end = sections[num]
        return [(i, lines[i - 1]) for i in range(start + 1, end)]

    in_readiness = False
    for i, l in body("3"):
        if m := FEATURE_ROW.match(l):
            prd.features[m.group(1)] = (i, m.group(3).strip(), m.group(4).strip())
        if READINESS_HEADER.match(l):
            in_readiness = True
            continue
        if in_readiness:
            if not l.startswith("|"):
                in_readiness = False
            elif m := READINESS_ROW.match(l):
                prd.readiness[m.group(1).strip()] = (i, Counter(dict(zip(STATUSES, map(int, m.groups()[1:])))))
    if not prd.features:
        raise StructureError("3절 기능 목록 표를 찾지 못했다")
    if strict and not prd.readiness:
        raise StructureError("3절 도메인별 준비 상태 표를 찾지 못했다")

    in_log = False
    for i, l in body("4"):
        if l.startswith("#"):
            in_log = l.startswith("#### ") and "결정 기록" in l
            continue
        if in_log:
            prd.log_lines.add(i)
            continue
        if STATUS_WITH_DATE.search(l) or CONFIRMED_MARK.search(l):
            prd.marked_lines.append(i)
        if OLD_DISCUSS_MARK.search(l):
            prd.old_marks.append(i)
        if DEFERRED_MARK.search(l):
            prd.deferred_marks.append(i)
        if PLAIN_NEED_MARK.search(l):
            prd.plain_need_marks.append(i)
        if m := REQ_LINE.match(l):
            st = REQ_OPEN_STATUS.search(l)
            prd.requirements.append((i, m.group(1), st.group(1) if st else "확정"))
    if not prd.requirements:
        raise StructureError("4절에서 요구사항 줄(`- **ID** 내용`)을 찾지 못했다")

    prd.out_of_scope = "\n".join(l for _, l in body("5"))
    for _, l in body("5"):
        if m := OUT_OF_SCOPE_ID.match(l):
            prd.out_of_scope_ids.add(m.group(1))

    for i, l in body("6"):
        if m := OQ_ROW.match(l):
            prd.open_oqs[m.group(1)] = i
    if not any(l.startswith("| ID | 질문") for _, l in body("6")):
        raise StructureError("6절 열린 질문 표를 찾지 못했다")
    return prd


def base_status(status: str) -> str:
    # "확정 · 시작 시점 결정 필요" 처럼 뒤에 붙은 말은 빼고 앞의 상태만 본다.
    return status.split(" · ")[0].strip()


def check_prd(prd: Prd) -> list[Finding]:
    f: list[Finding] = []
    add = lambda line, msg: f.append(Finding("PRD.md", line, msg))  # noqa: E731

    seen: dict[str, int] = {}
    for line in prd.marked_lines:
        add(line, "본문에 확정 표시나 상태 뒤 날짜가 있다. 확정은 표시하지 않고, 정해야 하는 줄에만 ``· `결정 필요` ``를 날짜 없이 단다. 날짜는 결정 기록에 쓴다 (AGENTS.md「상태와 출처」)")
    for line in prd.plain_need_marks:
        add(line, "결정 필요 표시는 백틱으로 감싼다: ``· `결정 필요` `` (AGENTS.md「상태와 출처」)")
    for line in prd.deferred_marks:
        add(line, "본문에 `· 보류`가 있다. 보류한 기능 · 내용은 3절 · 4절에서 빼고 5절 범위 밖에 ID와 함께 옮긴다 (AGENTS.md「상태와 출처」)")
    for line in prd.old_marks:
        add(line, "`· 논의`는 쓰지 않는다. 정해졌으면 표시를 지우고, 정해야 하면 ``· `결정 필요` ``를 단다 (AGENTS.md「상태와 출처」)")
    for line, rid, status in prd.requirements:
        if rid in seen:
            add(line, f"{rid}가 4절에 두 번 있다 ({seen[rid]}줄). 요구사항 ID는 한 줄에만 쓴다 (AGENTS.md「ID」)")
        seen.setdefault(rid, line)

    req_status = {rid: (line, status) for line, rid, status in prd.requirements}
    for rid, (line, _, status) in prd.features.items():
        if rid not in req_status:
            add(line, f"{rid}가 3절 기능 목록에는 있는데 4절 요구사항에 없다 (AGENTS.md「구조」: 3절과 4절은 항상 같게)")
            continue
        if base_status(status) not in STATUSES:
            add(line, f"{rid}의 3절 상태 `{status}`는 확정 · 결정 필요로 시작해야 한다")
            continue
        req_line, rstatus = req_status[rid]
        if rstatus and base_status(status) != rstatus:
            add(req_line, f"{rid} 상태가 4절은 `{rstatus}`, 3절 기능 목록은 `{status}`({line}줄)다. 둘을 같게 맞춘다 (AGENTS.md「구조」)")
    for line, rid, _ in prd.requirements:
        if rid not in prd.features:
            add(line, f"{rid}가 4절 요구사항에는 있는데 3절 기능 목록에 없다 (AGENTS.md「구조」: 3절과 4절은 항상 같게)")

    counted: dict[str, Counter] = {}
    for rid, (_, domain, status) in prd.features.items():
        if base_status(status) in STATUSES:
            counted.setdefault(domain, Counter())[base_status(status)] += 1
    for domain in sorted(set(counted) | set(prd.readiness)):
        want = counted.get(domain, Counter())
        if domain not in prd.readiness:
            add(prd.sections["3"][0], f"도메인별 준비 상태 표에 `{domain}` 줄이 없다")
            continue
        line, have = prd.readiness[domain]
        if any(have[s] != want[s] for s in STATUSES):
            exp = " · ".join(f"{s} {want[s]}" for s in STATUSES)
            add(line, f"`{domain}` 준비 상태 개수가 기능 목록과 다르다. 기능 목록으로 세면 {exp}다")

    for rid in sorted(prd.out_of_scope_ids & set(prd.features)):
        add(prd.features[rid][0], f"{rid}가 5절 범위 밖에도 있고 3절 기능 목록에도 있다. 범위 밖이면 3절 · 4절에서 빼고, 다시 범위로 넣으면 5절에서 뺀다 (AGENTS.md「상태와 출처」)")

    six_start, six_end = prd.sections["6"]
    for i, l in enumerate(prd.lines, 1):
        if six_start <= i < six_end or i in prd.log_lines or "닫" in l:
            continue
        for oq in sorted(set(re.findall(rf"\b{OQ_ID}\b", l))):
            if oq not in prd.open_oqs:
                add(i, f"{oq}를 가리키는데 6절 열린 질문 표에 없다(닫힌 질문). 결과를 이 줄에 반영하고 OQ 표시를 지운다")
    return f


def check_be(root: Path, prd: Prd) -> list[Finding]:
    # be/ 가 닫힌 OQ 를 출처로 적는 것은 정상이라 보지 않는다. 요구사항 ID 만 본다.
    f = []
    known = set(prd.features) | {rid for _, rid, _ in prd.requirements}
    for path in sorted((root / "be").glob("*.md")):
        for i, l in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            for rid in sorted(set(re.findall(rf"\b{REQ_ID}\b", l))):
                if rid not in known:
                    f.append(Finding(f"be/{path.name}", i, f"{rid}는 PRD에 없는 요구사항 ID다. PRD의 ID로 고친다 (AGENTS.md「be/ 폴더」)"))
    return f


def check_diff(base_text: str, prd: Prd) -> list[Finding]:
    f = []
    base = parse(base_text, strict=False)
    six = prd.sections["6"][0]
    head_lines = prd.lines
    added = [l for l in head_lines if l not in set(base.lines)]

    for oq in sorted(set(base.open_oqs) - set(prd.open_oqs), key=lambda x: int(x[3:])):
        if not any(re.search(rf"\b{oq}\b", l) and "닫" in l for l in added):
            f.append(Finding("PRD.md", six, f"6절 표에서 {oq}를 지웠는데, 이번 변경에 `{oq} 닫음` 기록이 없다. 결과를 반영한 요구사항의 결정 기록에 `{oq} 닫음`을 적는다 (AGENTS.md「구조」)"))

    base_mentioned = set(re.findall(rf"\b{OQ_ID}\b", base_text))
    for oq, line in prd.open_oqs.items():
        if oq not in base.open_oqs and oq in base_mentioned:
            f.append(Finding("PRD.md", line, f"{oq}는 전에 쓴 OQ 번호다. 새 질문은 마지막 번호 다음을 쓴다 (AGENTS.md「ID」: 재사용하지 않음)"))

    base_ids = set(base.features) | {rid for _, rid, _ in base.requirements}
    head_ids = set(prd.features) | {rid for _, rid, _ in prd.requirements}
    for rid in sorted(base_ids - head_ids - prd.out_of_scope_ids):
        f.append(Finding("PRD.md", prd.sections["3"][0], f"{rid}가 사라졌다. 요구사항 ID는 지우지 않는다. 범위에서 뺄 때는 5절 범위 밖 표의 ID 칸으로 옮긴다 (AGENTS.md「ID」)"))
    return f


def git_show(root: Path, rev: str, path: str) -> str | None:
    r = subprocess.run(["git", "-C", str(root), "show", f"{rev}:{path}"], capture_output=True, text=True)
    return r.stdout if r.returncode == 0 else None


def annotate(findings: list[Finding]) -> None:
    for x in findings:
        loc = f"file={x.file}" + (f",line={x.line}" if x.line else "")
        msg = x.message.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")
        print(f"::error {loc}::{msg}")


def markdown(findings: list[Finding], sha: str, repo: str) -> str:
    out = []
    if not findings:
        out.append(f"✅ **형식 검사 통과** · 커밋 `{sha[:7]}`")
        return "\n".join(out)
    out.append(f"❌ **형식 검사 {len(findings)}건** · 커밋 `{sha[:7]}`")
    out.append("")
    for x in findings:
        at = f"{x.file}:{x.line}" if x.line else x.file
        link = f"https://github.com/{repo}/blob/{sha}/{x.file}" + (f"#L{x.line}" if x.line else "") if sha and repo else ""
        out.append(f"- [{at}]({link}) {x.message}" if link else f"- `{at}` {x.message}")
    return "\n".join(out)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    ap.add_argument("--base")
    ap.add_argument("--markdown")
    args = ap.parse_args()
    root = Path(args.root)
    sha = os.environ.get("CHECK_SHA", "")
    repo = os.environ.get("GITHUB_REPOSITORY", "")
    in_actions = os.environ.get("GITHUB_ACTIONS") == "true"

    try:
        prd = parse((root / "PRD.md").read_text(encoding="utf-8"))
        findings = check_prd(prd) + check_be(root, prd)
        if args.base:
            base_text = git_show(root, args.base, "PRD.md")
            if base_text is None:
                raise StructureError(f"비교할 커밋 {args.base[:7]}의 PRD.md를 읽지 못했다")
            findings += check_diff(base_text, prd)
    except (StructureError, OSError) as e:
        msg = f"PRD 구조를 읽지 못해 검사하지 못했다: {e}. 절 제목이나 표 모양이 바뀌었으면 scripts/check-prd.py를 함께 고친다"
        print(f"::error file=PRD.md::{msg}" if in_actions else msg)
        if args.markdown:
            Path(args.markdown).write_text(f"⚠️ **형식 검사 못 함** · {msg}\n", encoding="utf-8")
        return 2

    if in_actions:
        annotate(findings)
    else:
        for x in findings:
            print(f"{x.file}:{x.line or ''} {x.message}")
    if args.markdown:
        Path(args.markdown).write_text(markdown(findings, sha, repo) + "\n", encoding="utf-8")
    print(f"지적 {len(findings)}건" if findings else "통과", file=sys.stderr)
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
