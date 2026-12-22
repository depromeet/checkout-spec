<p align="center">
  <img src=".github/assets/favicon.png" width="96" alt="CheckOut">
</p>

<h1 align="center">CheckOut</h1>

<p align="center">저장한 정보를 다시 꺼내 쓰는 공간</p>

CheckOut의 제품 스펙이다. 기획 · 디자인 · 웹 · 서버가 이 문서를 기준으로 만든다. **처음이면 [PRD.md](PRD.md)부터 읽는다.**

## Docs

| 파일 | 내용 |
| --- | --- |
| [PRD.md](PRD.md) | 기능 · 화면 상태 · 예외 · 결정 기록 |
| [be/](be/README.md) | 서버 API 스펙 |
| [ux-writing/](ux-writing/) | 화면 문구 · 챗봇 답변 가이드 |
| [AGENTS.md](AGENTS.md) | 문서 작성 규칙. 사람과 에이전트가 함께 따른다 |

## Repositories

| 파트 | 레포 |
| --- | --- |
| 서버 | [checkout-server](https://github.com/depromeet/checkout-server) |
| 웹 | [checkout-client](https://github.com/depromeet/checkout-client) |

## Contributing

1. 브랜치를 따서 고친다. main에는 직접 푸시할 수 없다
2. PR 템플릿 네 칸을 채운다
3. 작성자 파트를 뺀 두 파트에서 1명씩 승인받고 리뷰 스레드를 해결하면 머지된다
   - [be/](be/README.md)는 서버 파트만 고친다. 다른 파트의 PR이 be/를 바꾸면 머지되지 않는다
   - 서버 파트가 be/만 바꾼 PR은 관리자가 승인 없이 머지할 수 있다(Ruleset 관리자 우회). be/ 밖을 함께 바꾼 PR에는 쓰지 않는다

검사 규칙은 [.github/checks.md](.github/checks.md)에 있다.
