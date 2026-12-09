#!/usr/bin/env python3
"""Codex PRD 내용 검사의 댓글을 만든다. .github/workflows/prd-review.yml 이 실행한다. 규칙과 이유는 .github/checks.md 에 있다.

사용:
  python3 scripts/prd-review.py pending              "분석 중" 댓글
  python3 scripts/prd-review.py report <결과 JSON>   결과 댓글. 결과가 없거나 형식이 틀리면 "검사 못 함"
  python3 scripts/prd-review.py guard <auth.json> <결과 JSON>
      결과에 로그인 토큰 값이 들어 있으면 결과 파일을 지운다. PRD 에 숨긴 지시문으로 Codex 가 토큰을 출력하게 만들어도 댓글로 나가지 않게 한다.

환경변수: GITHUB_REPOSITORY, HEAD_SHA(검사한 PR head 커밋), RUN_URL(실행 주소), REREVIEW(true 면 다시 검사)
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

MARKER = "<!-- prd-review -->"
KINDS = {
    "contradiction": "다른 줄과 모순",
    "oq-answered": "닫아야 할 OQ",
    "oq-conflict": "확정과 열린 OQ가 부딪힘",
    "decision-log": "결정 기록 빠짐",
    "be-mismatch": "PRD와 be/가 다름",
    "be-new-decision": "be/에서 기획을 새로 정함",
}


def env(name: str) -> str:
    return os.environ.get(name, "")


def title() -> str:
    return "PRD 내용 검사 (Codex, 다시)" if env("REREVIEW") == "true" else "PRD 내용 검사 (Codex)"


def head_line() -> str:
    sha, run = env("HEAD_SHA"), env("RUN_URL")
    parts = [f"커밋 `{sha[:7]}`"] if sha else []
    if run:
        parts.append(f"[실행 보기]({run})")
    return " · ".join(parts)


def pending() -> str:
    return "\n".join([MARKER, f"### {title()}", "", f"⏳ **분석 중** · {head_line()}", "", "몇 분 걸린다. 끝나면 이 댓글이 결과로 바뀐다."])


def failed(why: str) -> str:
    return "\n".join([MARKER, f"### {title()}", "", f"⚠️ **검사 못 함** · {head_line()}", "", why, "", "다시 검사하려면 PR에 `/prd-review` 댓글을 쓴다."])


def valid(result) -> bool:
    if not isinstance(result, dict) or result.get("status") not in ("pass", "fail") or not isinstance(result.get("findings"), list):
        return False
    for f in result["findings"]:
        if not isinstance(f, dict) or f.get("kind") not in KINDS or f.get("severity") not in ("error", "question"):
            return False
        for side in ("changed", "other"):
            q = f.get(side)
            if not isinstance(q, dict) or not isinstance(q.get("file"), str) or not isinstance(q.get("line"), int):
                return False
    return True


def one_line(s: str) -> str:
    return " ".join(str(s).split())


def where(q: dict) -> str:
    at = f"{q['file']}:{q['line']}"
    repo, sha = env("GITHUB_REPOSITORY"), env("HEAD_SHA")
    if repo and sha:
        return f"[{at}](https://github.com/{repo}/blob/{sha}/{q['file']}#L{q['line']})"
    return f"`{at}`"


def report(path: Path) -> str:
    try:
        result = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return failed("결과가 없다. 실행 로그를 확인한다 (시크릿 없음, 로그인 만료, Codex 실패 등).")
    if not valid(result):
        return failed("결과 형식이 맞지 않다. 실행 로그를 확인한다.")

    findings = sorted(result["findings"], key=lambda f: f["severity"] != "error")
    new = "새 " if env("REREVIEW") == "true" else ""
    out = [MARKER, f"### {title()}", ""]
    if not findings:
        out += [f"✅ **{new}모순 · 확인 필요 없음** · {head_line()}"]
    else:
        errors = sum(f["severity"] == "error" for f in findings)
        out += [f"❌ **{new}모순 {errors}건, {new}확인 필요 {len(findings) - errors}건** · {head_line()}"]
        for n, f in enumerate(findings, 1):
            label = "모순" if f["severity"] == "error" else "확인 필요"
            out += [
                "",
                f"**{n}. [{label}] {KINDS[f['kind']]}**",
                f"- 바뀐 줄: {where(f['changed'])} {one_line(f['changed'].get('quote', ''))}",
                f"- 맞닿은 줄: {where(f['other'])} {one_line(f['other'].get('quote', ''))}",
                f"- 이유: {one_line(f.get('reason', ''))}",
                f"- 고칠 방법: {one_line(f.get('fix', ''))}",
            ]
    out += ["", "머지를 막지 않는다. 고친 뒤 다시 보려면 PR에 `/prd-review` 댓글을 쓴다. 다시 검사는 이전 댓글에서 지적한 것을 빼고 새 지적만 적는다."]
    return "\n".join(out)


def secrets(value) -> list[str]:
    if isinstance(value, dict):
        return [s for v in value.values() for s in secrets(v)]
    if isinstance(value, list):
        return [s for v in value for s in secrets(v)]
    return [value] if isinstance(value, str) and len(value) >= 16 else []


def guard(auth: Path, result: Path) -> int:
    if not result.exists():
        return 0
    try:
        values = secrets(json.loads(auth.read_text(encoding="utf-8")))
    except (OSError, ValueError):
        values = []
    text = result.read_text(encoding="utf-8", errors="replace")
    # 토큰 전체가 아니라 앞부분만 나와도 막는다.
    if any(v in text or v[:16] in text for v in values):
        result.unlink()
        print("::warning::Codex 결과에 로그인 정보가 들어 있어 버렸다. 실행 로그와 PR 변경을 확인한다")
    return 0


def main(argv: list[str]) -> int:
    if argv[:1] == ["pending"]:
        print(pending())
    elif argv[:1] == ["report"] and len(argv) == 2:
        print(report(Path(argv[1])))
    elif argv[:1] == ["guard"] and len(argv) == 3:
        return guard(Path(argv[1]), Path(argv[2]))
    else:
        print(__doc__, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
