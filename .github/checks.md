# PR 검사

`PRD.md` · `be/`를 바꾸는 PR에 두 검사가 돌고, 결과를 PR 댓글로 남긴다.

| 검사 | 보는 것 | 언제 |
| --- | --- | --- |
| 형식 (`scripts/check-prd.py`) | AGENTS.md 형식 규칙: 3절 · 4절 ID와 상태(확정 · 결정 필요), 준비 상태 개수, 본문에 확정 표시 · 날짜 · `· 논의` · `· 보류` · 백틱 없는 결정 필요가 없는지, 범위에서 뺀 ID는 5절에만, OQ를 지우면 같은 변경에 "OQ-NN 닫음" | 푸시마다 |
| 내용 (Codex, `.github/codex/prd-review.md`) | 바뀐 줄이 다른 도메인 · `be/`와 모순인지, 답이 나왔는데 열린 OQ, 빠진 결정 기록 | PR당 한 번 |

- main으로 가는 모든 PR은 `review-policy`(`scripts/review-policy.py`)가 승인을 본다. 작성자 파트를 뺀 두 파트에서 1명씩 승인해야 통과한다. `be/`는 서버 파트만 고칠 수 있어, 다른 파트가 `be/`를 바꾸면 승인과 상관없이 실패한다. 서버 파트가 `be/`만 바꾼 PR은 관리자가 Ruleset 우회로 머지할 수 있다(이 경우에만 쓴다). 그룹은 `.github/review-groups.yml`
- main으로 가는 모든 PR은 `pr-format`(`scripts/check-pr.py`)이 제목 접두어 · 길이와 본문 네 칸(`.github/PULL_REQUEST_TEMPLATE.md`) · 40줄 이내를 본다. 본문만 고쳐도 다시 돌고 결과를 댓글로 남긴다
- 내용 검사는 분명하면 **모순**, 아니면 **확인 필요**로 적는다. 머지를 막지 않는다
- 다시 보려면 PR에 `/prd-review` 댓글을 쓴다. 이전 댓글의 지적은 빼고 새 지적만 적는다
- 형식 검사는 PR 전에 돌려 볼 수 있다: `python3 scripts/check-prd.py --base origin/main`

## 관리 (승환)

- Codex 로그인은 environment `codex`(main 브랜치만)의 시크릿 `CODEX_AUTH_JSON`이다. 서버 레포 문서 검사와 같은 로그인이다
- 매주 다시 로그인해 두 레포 시크릿을 같이 바꾼다. 6일이 지나면 `auth-age` 잡이 실패한다
  ```bash
  CODEX_HOME=~/.codex-ci codex login
  jq -c . ~/.codex-ci/auth.json | gh secret set CODEX_AUTH_JSON -R depromeet/checkout-spec --env codex
  jq -c . ~/.codex-ci/auth.json | gh secret set CODEX_AUTH_JSON -R depromeet/checkout-server
  ```
