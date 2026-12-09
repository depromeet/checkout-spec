# PR 검사

`PRD.md` · `be/`를 바꾸는 PR에는 검사 두 가지가 돈다. 둘 다 PR에 댓글로 결과를 남긴다.

| 검사 | 보는 것 | 언제 | 머지 |
| --- | --- | --- | --- |
| 형식 검사 (`prd-check.yml`) | AGENTS.md의 형식 규칙 | 푸시마다 | 실패하면 빨간 X |
| 내용 검사 (`prd-review.yml`, Codex) | 바뀐 줄이 PRD · be/의 다른 곳과 어긋나는지 | PR당 한 번 + `/prd-review` 댓글 | 막지 않음 |

## 형식 검사

`scripts/check-prd.py`가 본다. 규칙으로 판단할 수 있는 것만 본다.

- 요구사항 줄이 `- **ID** 내용 · 상태 (날짜)`로 끝나는지
- 3절 기능 목록과 4절 요구사항의 ID · 상태가 같은지. 3절의 `확정 · ○○ 논의`는 앞의 상태만 본다
- 3절 도메인별 준비 상태의 개수가 기능 목록과 맞는지
- 4절에 같은 요구사항 ID가 두 번 나오지 않는지
- 보류인 요구사항이 5절 표에 있는지
- 본문이 6절 표에 없는(닫힌) OQ를 가리키지 않는지. 결정 기록 안의 줄과 "닫"이 든 줄은 뺀다
- `be/`가 PRD에 없는 요구사항 ID를 가리키지 않는지. `be/`가 닫힌 OQ를 출처로 적는 것은 정상이라 보지 않는다
- 바뀐 부분 (PR은 base와 갈라진 곳부터, main 푸시는 직전 푸시부터)
  - 6절 표에서 OQ를 지웠으면, 이번 변경에서 더한 줄에 `OQ-NN`과 "닫"이 함께 있어야 한다
  - 새 OQ가 전에 쓴 번호를 다시 쓰지 않는지
  - 요구사항 ID가 사라지지 않았는지

PR에 댓글 하나를 두고 푸시마다 "검사 중" → 결과로 고친다. 걸린 줄은 PR의 Files 탭에도 표시된다. 절 제목이나 표 모양이 바뀌어 읽지 못하면 "검사 못 함"으로 실패한다. 이때는 `scripts/check-prd.py`를 함께 고친다.

로컬에서 돌리기

```bash
python3 scripts/check-prd.py --base origin/main
python3 -m unittest discover -s scripts -p 'test_*.py'
```

## 내용 검사 (Codex)

읽고 판단해야 하는 것을 본다. 지시문은 `.github/codex/prd-review.md`, 결과 형식은 `.github/codex/prd-review.schema.json`이다. 지적은 모두 이번 변경으로 바뀐 줄이 한쪽에 있어야 한다.

- 바뀐 줄이 다른 줄과 모순 (가져오기 · 컬렉션 · 채팅이 같은 저장물을 다루는 곳)
- 바뀐 줄이 답이 됐는데 6절에 열려 있는 OQ
- 확정으로 정한 줄과 같은 내용을 묻는 OQ가 열려 있음
- 결론을 바꿨는데 결정 기록에 줄이 없음
- PRD와 `be/`가 다름, `be/`에서 기획을 새로 정함

지적마다 둘 중 하나를 붙인다. 두 줄을 같이 지킬 수 없는 게 분명하면 **모순**, 확실하지 않으면 **확인 필요**다. 논의 · 보류인 줄과 부딪히면 확인 필요다.

**언제 도는가**

- PR이 열리거나 draft에서 ready로 바뀔 때 한 번 돈다. draft, `skip-ai-review` 라벨, 이미 검사 댓글이 있으면 건너뛴다. PR에 푸시해도 다시 돌지 않는다
- 쓰기 권한이 있는 사람이 PR에 `/prd-review` 댓글을 쓰면 다시 검사한다. 이 PR의 이전 검사 댓글에서 지적한 것은 고쳐졌든 아니든 빼고 새 지적만 적는다
- 시작하면 바로 "분석 중" 댓글을 달고, 끝나면 그 댓글을 결과로 고친다. 실패하거나 취소되면 "검사 못 함"으로 고친다
- 검사 한 번에 댓글 하나다. 이전 검사 댓글은 고치지 않는다. 다시 검사가 이전 지적을 빼려면 남아 있어야 한다
- 이 워크플로는 main의 파일로 돈다(`pull_request_target`, `issue_comment`). 브랜치에서 고친 내용은 머지한 뒤에 적용된다

**안전**

- Codex는 environment `codex`의 시크릿을 쓰는 `review` 잡에서 읽기 전용 샌드박스로 돈다. PR 내용은 읽기만 하고 실행하지 않는다. 댓글은 다른 잡이 쓴다
- environment `codex`는 main 브랜치에서 도는 실행만 쓸 수 있게 둔다. 브랜치에 워크플로를 올려 시크릿을 꺼내지 못하게 하기 위해서다. main에 직접 푸시할 수 있는 사람까지는 막지 못한다
- PR에 숨긴 지시문으로 Codex가 로그인 정보를 출력하게 만들어도 나가지 않게 한다. 토큰 값은 실행 로그에서 가리고, 결과에 섞이면 댓글을 쓰지 않는다
- 외부 포크 PR에는 돌지 않는다

**인증**: Codex 구독 로그인 파일(`auth.json`)을 environment `codex`의 시크릿 `CODEX_AUTH_JSON`에 둔다. 서버 레포(`depromeet/checkout-server`)의 문서 검사와 같은 로그인을 쓴다.

- 처음 한 번 environment를 만든다. 레포 Settings → Environments → New environment `codex` → Deployment branches and tags에서 `main`만 허용
- 로그인은 평소 쓰는 로그인과 따로 한다. 같은 로그인을 쓰면 PC의 Codex가 토큰을 갱신할 때 시크릿의 토큰이 무효가 될 수 있다
  ```bash
  mkdir -p ~/.codex-ci
  printf 'cli_auth_credentials_store = "file"\n' > ~/.codex-ci/config.toml
  CODEX_HOME=~/.codex-ci codex login
  jq -c . ~/.codex-ci/auth.json | gh secret set CODEX_AUTH_JSON -R depromeet/checkout-spec --env codex
  jq -c . ~/.codex-ci/auth.json | gh secret set CODEX_AUTH_JSON -R depromeet/checkout-server
  ```
- 시크릿은 한 줄로 줄여 넣는다(`jq -c`). 여러 줄이면 GitHub이 로그에서 줄마다 가려 `{`, `}` 같은 짧은 줄까지 `***`로 바뀐다
- Codex는 로그인이 약 8일 지나면 토큰을 갱신하는데, CI는 갱신된 토큰을 시크릿에 다시 쓸 수 없다. 그래서 매주 위 명령으로 다시 로그인해 두 레포의 시크릿을 같이 바꾼다. `auth-age` 잡이 매일 한 번 마지막 로그인 시각을 보고, 6일이 지났으면 실패로 표시한다
- 시크릿이 없거나 로그인이 만료돼 Codex가 돌지 못하면 "검사 못 함"을 남긴다. 머지는 막히지 않는다
