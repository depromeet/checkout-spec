#!/usr/bin/env python3
"""main으로 가는 PR의 파트별 승인 검사. 워크플로: .github/workflows/review-policy.yml

규칙
  - 필요한 그룹 = 전체 그룹 - 작성자의 그룹. 작성자가 어느 그룹에도 없으면 전체 그룹
  - 필요한 그룹마다 승인한 사람이 1명 이상이면 통과
  - 사람마다 가장 최근 리뷰 상태만 본다. 승인 뒤 변경 요청 · 승인 취소(dismissed)면 승인이 아니다
    - 코멘트만 남긴 리뷰(COMMENTED)는 이전 상태를 바꾸지 않는다 (GitHub의 승인 판정과 같다)
  - 작성자 본인의 리뷰는 세지 않는다
  - 그룹 파일은 PR 브랜치가 아니라 main의 것을 읽는다
  - be/(서버 API 스펙)는 서버 파트만 고친다
    - be/ 아래 파일을 바꾼 PR의 작성자가 server 그룹이 아니면 승인과 상관없이 실패

환경 변수: GH_TOKEN, REPO(owner/name), PR_NUMBER, PR_AUTHOR, [GROUPS_REF=main], [GITHUB_STEP_SUMMARY]
"""

import base64
import json
import os
import sys
import urllib.request

GROUPS_PATH = ".github/review-groups.yml"
STATE_CHANGING = {"APPROVED", "CHANGES_REQUESTED", "DISMISSED"}
OWNED_DIR = "be/"
OWNER_GROUP = "server"


def parse_groups(text):
    """`그룹:` 줄 아래 `- 아이디` 줄만 있는 단순한 YAML을 읽는다. 순서를 지킨다."""
    groups = {}
    current = None
    for raw in text.splitlines():
        line = raw.split("#", 1)[0].rstrip()
        if not line.strip():
            continue
        if not line[0].isspace() and line.endswith(":"):
            current = line[:-1].strip()
            groups[current] = []
        elif line.strip().startswith("- ") and current is not None:
            groups[current].append(line.strip()[2:].strip())
        else:
            raise ValueError(f"{GROUPS_PATH}를 읽을 수 없는 줄: {raw!r}")
    if not groups or any(not members for members in groups.values()):
        raise ValueError(f"{GROUPS_PATH}에 그룹이 없거나 빈 그룹이 있다")
    return groups


def latest_states(reviews, author):
    """사람별 가장 최근 리뷰 상태. reviews는 API가 주는 순서(오래된 것부터)."""
    states = {}
    for r in sorted(reviews, key=lambda r: (r.get("submitted_at") or "", r.get("id") or 0)):
        login = ((r.get("user") or {}).get("login") or "").lower()
        if not login or login == author.lower():
            continue
        if r.get("state") in STATE_CHANGING:
            states[login] = r["state"]
    return states


def owned_paths(files):
    """바뀐 파일 중 be/ 아래 것. 이름을 바꾼 파일은 바꾸기 전 경로도 본다."""
    return sorted({p for p in files if p.startswith(OWNED_DIR)})


def evaluate(groups, author, reviews, files):
    lower = {g: {m.lower() for m in ms} for g, ms in groups.items()}
    author_groups = [g for g, ms in lower.items() if author.lower() in ms]
    owned = owned_paths(files)

    if owned and OWNER_GROUP not in author_groups:
        rule, required = "owned-by-server", []
    else:
        rule, required = "parts", [g for g in groups if g not in author_groups]

    approvers = {u for u, s in latest_states(reviews, author).items() if s == "APPROVED"}
    approvals = {g: sorted(approvers & lower[g]) for g in required}
    missing = [g for g in required if not approvals[g]]
    return {
        "rule": rule,
        "author_groups": author_groups,
        "required": required,
        "approvals": approvals,
        "missing": missing,
        "blocked_paths": owned if rule == "owned-by-server" else [],
        "passed": rule != "owned-by-server" and not missing,
    }


def summary(result, author):
    author_group = ", ".join(result["author_groups"]) or "없음"
    lines = ["## review-policy", ""]
    if result["rule"] == "owned-by-server":
        lines.append(f"실패. 작성자 그룹: {author_group} / be/는 서버 파트만 고친다")
        lines += ["", "be/에서 고칠 것은 PRD 열린 질문이나 서버 파트 요청으로 남긴다. 이 PR에서는 아래 파일을 뺀다.", ""]
        lines += [f"- `{p}`" for p in result["blocked_paths"]]
        lines += ["", f"작성자: `{author}`"]
        return "\n".join(lines) + "\n"
    if result["passed"]:
        lines.append(f"통과. 작성자 그룹: {author_group}")
    else:
        lines.append(f"실패. 작성자 그룹: {author_group} / 빠진 그룹: {', '.join(result['missing'])}")
    lines += ["", f"작성자: `{author}`", "", "| 필요한 그룹 | 승인 |", "| --- | --- |"]
    for g in result["required"]:
        who = " ".join(f"`{u}`" for u in result["approvals"][g]) or "없음"
        lines.append(f"| {g} | {who} |")
    return "\n".join(lines) + "\n"


def api(path, token):
    req = urllib.request.Request(
        f"https://api.github.com/{path}",
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        },
    )
    with urllib.request.urlopen(req) as resp:
        return json.load(resp)


def fetch_reviews(repo, pr, token):
    reviews, page = [], 1
    while True:
        batch = api(f"repos/{repo}/pulls/{pr}/reviews?per_page=100&page={page}", token)
        reviews += batch
        if len(batch) < 100:
            return reviews
        page += 1


def fetch_files(repo, pr, token):
    """PR에서 바뀐 파일 경로. 이름을 바꾼 파일은 바꾸기 전 경로도 넣는다."""
    files, page = [], 1
    while True:
        batch = api(f"repos/{repo}/pulls/{pr}/files?per_page=100&page={page}", token)
        for f in batch:
            files.append(f["filename"])
            if f.get("previous_filename"):
                files.append(f["previous_filename"])
        if len(batch) < 100:
            return files
        page += 1


def fetch_groups(repo, ref, token):
    data = api(f"repos/{repo}/contents/{GROUPS_PATH}?ref={ref}", token)
    return parse_groups(base64.b64decode(data["content"]).decode("utf-8"))


def main():
    token = os.environ["GH_TOKEN"]
    repo = os.environ["REPO"]
    pr = os.environ["PR_NUMBER"]
    author = os.environ["PR_AUTHOR"]
    ref = os.environ.get("GROUPS_REF", "main")

    groups = fetch_groups(repo, ref, token)
    result = evaluate(groups, author, fetch_reviews(repo, pr, token), fetch_files(repo, pr, token))
    text = summary(result, author)
    print(text)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
            f.write(text)
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
