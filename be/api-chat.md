# API 스펙 — 채팅

- 기준: [PRD 4-4 채팅](../PRD.md#4-4-채팅)
- 서버 develop(개발 서버)의 지금 동작을 적는다. 서버 동작을 바꾸면 같은 때 고친다
- 화면 문구는 이 스펙에 적지 않는다. PRD 4-4 화면 상태를 따른다

---

## 공통 규칙

[인증 · 계정 API 스펙](api-auth.md#공통-규칙)과 같은 규칙이다.

- 경로는 `/api/v1/...`
- 인증은 `Authorization: Bearer <액세스 토큰>`
- 성공 응답은 `{ "data": ... }`. 내용이 없으면 204
- 실패 응답은 `{ "code": "...", "message": "..." }`
- 시각은 UTC ISO-8601 문자열

채팅 API 공통 에러

| HTTP | code | 언제 |
|---|---|---|
| 403 | `AUTH_TERMS_AGREEMENT_REQUIRED` | 외부 AI 전송 동의를 철회했거나 필수 약관 동의가 남은 회원이 질문 보내기(C-2) · 다시 묻기(C-4)를 부름 (PRD COMMON-03) |

- 403은 C-2와 C-4에서만 난다
- C-1 · C-3 · C-5는 철회해도 부를 수 있다. 이전 대화 보기와 [새 대화 시작하기]는 그대로 쓴다 (PRD COMMON-03)
- 화면이 철회 상태를 아는 기준은 내 정보의 `aiTransferAgreed`다. 가입을 마친 회원(`termsAgreementRequired` 거짓)에서 이 값이 거짓이면 철회다 ([인증 · 계정 A-5](api-auth.md#a-5-내-정보)). 철회 상태면 입력창을 끄고, [다시 시도하기]를 누르면 동의 창을 띄운다
- 철회 전용 코드는 없다. 필수 약관 동의가 남은 경우와 같은 코드다 ([인증 · 계정 3절 1번](api-auth.md#3-정할-것))
- 지금 상태: 필수 약관 동의가 남았거나 동의를 철회한 회원은 C-2 · C-4에서 403이다

---

## 1. API 목록

| # | 메서드 · 경로 | 하는 일 | 쓰는 화면 |
|---|---|---|---|
| C-1 | `GET /api/v1/chats/current` | 채팅 화면 불러오기 | 챗봇 탭 진입, 다시 들어옴 |
| C-2 | `POST /api/v1/chats/current/messages` | 질문 보내기 | 전송 버튼 |
| C-3 | `GET /api/v1/chats/current/messages/{messageId}` | 답변 하나 다시 불러오기 | 답변을 기다리는 동안 2~3초마다 |
| C-4 | `POST /api/v1/chats/current/messages/{messageId}/retry` | 다시 묻기 | 실패 안내의 버튼 |
| C-5 | `POST /api/v1/chats` | 새 대화 시작하기 | 더보기 메뉴 |

- 지금은 회원당 대화가 하나라 `current`로 부른다. 나중에 채팅방이 여러 개가 되면 `/chats`, `/chats/{chatId}`를 더하고 `current`는 그대로 둔다
- 관련 저장물을 눌러 원문을 여는 것은 채팅 API가 아니라 저장물의 "원문 열기" API를 쓴다 (4절)

---

## 2. 공통 모양

### 메시지

```json
{
  "id": 102,
  "role": "ASSISTANT",
  "status": "DONE",
  "content": "노션 회의록 템플릿을 저장해 두셨어요. 안건 · 결정 · 할 일 칸이 나뉜 양식이에요.",
  "failCode": null,
  "retryable": false,
  "createdAt": "2026-12-12T03:00:10Z",
  "references": [
    { "savedItemId": 55, "title": "노션 회의록 템플릿", "savedAt": "2026-11-20T01:00:00Z",
      "originalUrl": "https://...",
      "cited": true, "memoOnly": false, "deleted": false },
    { "savedItemId": 31, "title": "주간 회고 양식", "savedAt": "2026-11-20T02:00:00Z",
      "originalUrl": "https://...",
      "cited": false, "memoOnly": true, "deleted": false }
  ]
}
```

| 필드 | 설명 |
|---|---|
| `role` | `USER`(질문), `ASSISTANT`(답변) |
| `status` | `GENERATING`(만드는 중), `DONE`, `FAILED`. 질문은 항상 `DONE` |
| `content` | 말풍선의 글. 만드는 중이거나 실패하면 빈 문자열. 답변 글은 굵게(`**글**`), 목록(`- `), 줄바꿈만 쓴다. 링크 · 이미지 · 표는 들어가지 않는다 (PRD 4-4 제약). 서버는 AI에 이렇게 쓰도록 지시할 뿐 받은 글을 검사하거나 고치지 않아, 드물게 다른 서식이 섞여 올 수 있다. 와이어프레임의 굵은 첫 줄도 이 글 안의 굵은 글씨다 |
| `failCode` | `FAILED`일 때만. `ERROR`, `LIMIT_EXCEEDED`. `LIMIT_EXCEEDED`는 질문 30번 한도뿐 아니라 비용 안전장치(토큰 상한)에 걸렸을 때도 이 값이다. 이때 `dailyLimit.used`가 `limit`보다 작을 수 있다 |
| `retryable` | 참이면 [다시 시도하기]를 보여 준다. 대화의 마지막 메시지가 `ERROR` 실패일 때만 참이다 |
| `references` | 답변의 관련 저장물. 최대 5개, 답변에 쓴 것(`cited`가 참)이 먼저 온다. 화면은 `cited`가 참인 것만 이 순서대로 보여 준다. 질문과 실패한 답변은 빈 배열 |

관련 저장물

| 필드 | 설명 |
|---|---|
| `title`, `savedAt` | 목록에 보이는 제목과 저장일. 지금 저장물의 값이다 (제목을 고치면 예전 답변에도 바뀐 제목이 보인다). `memoOnly`가 참이면 `title`에 메모 글을 준다. 화면은 제목 자리에 한 줄로 보여 준다. 지우지 않은 저장물에 제목이 없으면 `title`은 `null`이다. 서버는 주소로 바꿔 주지 않고, 화면이 제목 자리에 `originalUrl`을 보여 준다 (PRD CHAT-02) |
| `originalUrl` | 원문을 새 탭으로 열 때 쓴다. 바로 열 수 있는 주소다. 시작 시점이 있는 유튜브 영상이면 서버가 `t=N`(초)을 붙여서 준다. 주소에 이미 `t`가 있으면 그대로 둔다. 웹은 그대로 연다 |
| `cited` | 참이면 답변에 쓴 저장물. 거짓이면 찾았지만 답변에 쓰지 않은 저장물이라 화면에 보여 주지 않는다 (PRD CHAT-02) |
| `memoOnly` | 참이면 "메모" 뱃지. 내용 없이 메모만 있는 저장물(유튜브 채널 · 지원하지 않는 링크처럼 링크만 저장된 것)이다. 정리에 실패해 메모만으로 찾아진 저장물은 거짓이고 `title`은 지금 제목이다(없으면 `null`). 답변 뒤에 메모를 지운 저장물은 거짓으로 바뀌고 `title`은 지금 제목이다 |
| `deleted` | 참이면 "삭제된 정보예요."로 보이고 누를 수 없다. 이때 다른 칸의 값은 아래 표와 같다 |

`deleted`가 참일 때

| 칸 | 값 |
|---|---|
| `title`, `originalUrl` | `null` |
| `memoOnly` | `false` |
| `savedAt`, `cited` | 그대로 |

상태별로 화면에 보이는 것 (서버는 상태만 준다)

| 상태 | 화면에 보이는 것 |
|---|---|
| `GENERATING` | 로딩 |
| `FAILED` + `ERROR` | 실패 안내 + [다시 시도하기] (`retryable`이 참일 때) |
| `FAILED` + `LIMIT_EXCEEDED` | 한도 초과 안내, [다시 시도하기] 없음 |

- 문구는 PRD 4-4 화면 상태를 따른다
- 답변 글(`DONE`의 `content`)은 서버가 만든다
- 관련 저장물을 찾지 못하면 안내 글을 `content`로 내려준다. 문구는 PRD 4-4 화면 상태와 [UX 라이팅 가이드](../ux-writing/UX_WRITING_GUIDE.md)를 따른다. 이때 `references`는 빈 배열이다
  - 비슷한 저장물을 찾았어도 답변에 쓴 것이 하나도 없으면 같다. 찾은 저장물은 버리고 주지 않는다 (PRD CHAT-02)
- 담은 개수나 순서를 묻는 질문이면 찾지 않고 정해진 안내 글을 `content`로 내려준다 (PRD CHAT-04). 상태는 `DONE`, `references`는 빈 배열이고 하루 한도에 센다

### 정리 중 안내

- C-1 ~ C-4 응답의 `hasProcessingItems`로 정한다. 참이면 정리 전 · 정리 중인 저장물이 있다
- 가장 마지막 메시지가 완료된 답변(`DONE`)이고 `hasProcessingItems`가 참일 때, 그 답변 아래에 붙인다
- 마지막 메시지가 `GENERATING`이나 `FAILED`이면 붙이지 않는다
- 예전 답변에는 붙이지 않는다
- 외부 AI 전송 동의를 철회했거나 필수 약관 동의가 남은 동안 `hasProcessingItems`는 항상 `false`다. 정리가 멈춰 있어 정리 중 안내를 붙이지 않는다

### 하루 한도

```json
{ "used": 5, "limit": 30, "resetAt": "2026-12-12T15:00:00Z" }
```

| 필드 | 설명 |
|---|---|
| `used` | 오늘 쓴 질문 수. 세는 기준은 [PRD CHAT-06](../PRD.md#4-4-채팅). 질문을 처음 물은 날(답변을 처음 만든 날)의 몫으로 센다. 탈퇴한 날 같은 계정으로 다시 가입한 회원은 예전 회원이 그날 쓴 질문 수를 이어서 센다 ([인증 · 계정](api-auth.md) A-8, PRD COMMON-04) |
| `limit` | 하루 한도 (30) |
| `resetAt` | 다시 채워지는 시각. 한국 시간 자정이다 (예: `2026-12-12T15:00:00Z`). 저장 한도와 같은 시각이다 (PRD CHAT-06, 4-1 하루 한도, 5절 2번) |

---

## 3. 상세

### C-1. 채팅 화면 불러오기

`GET /api/v1/chats/current?before={messageId}&limit=50`

| 파라미터 | 필수 | 설명 |
|---|---|---|
| `before` | 아니오 | 이 메시지보다 앞의 메시지를 받는다. 없으면 가장 최근부터 |
| `limit` | 아니오 | 기본 50, 1~100. 범위 밖이면 400 `INVALID_INPUT` |

응답 200

```json
{
  "data": {
    "chatId": 7,
    "hasSavedItems": true,
    "hasProcessingItems": false,
    "dailyLimit": { "used": 5, "limit": 30, "resetAt": "2026-12-12T15:00:00Z" },
    "messages": [ { "…메시지…": "" } ],
    "hasMore": false
  }
}
```

| 필드 | 설명 |
|---|---|
| `chatId` | 지금 대화. 아직 질문한 적이 없으면 `null`이고 `messages`는 빈 배열 |
| `hasSavedItems` | 거짓이면 0개 화면(PRD 4-4 화면 상태의 저장 안내 + [첫 링크 담기])을 보여 주고 전송 버튼을 끈다. 정리 전 · 정리 중인 저장물도 센다 |
| `hasProcessingItems` | 참이면 정리 전 · 정리 중인 저장물이 있다. 정리 중 안내에 쓴다 (2절 정리 중 안내) |
| `messages` | 오래된 것부터. 화면은 맨 아래(최신)를 보여 준다 |
| `hasMore` | 더 앞의 메시지가 있는지 |

- 대화가 없어도 404가 아니라 200이다
- 마지막 메시지가 `GENERATING`이면 화면은 로딩을 이어서 보여 주고 C-3으로 다시 불러온다 (W-04-1)

### C-2. 질문 보내기

`POST /api/v1/chats/current/messages`

요청

```json
{ "content": "회의록 템플릿 저장한 거 있었지?" }
```

| 필드 | 필수 | 설명 |
|---|---|---|
| `content` | 예 | 질문. 앞뒤 공백을 뺀 1~500자 (PRD: 질문은 500자까지 입력할 수 있다). 앞뒤 공백을 뺀 뒤의 길이로 센다. Kotlin `String.length` 기준이고 JS `length`와 같다. 저장할 때 앞뒤 공백을 떼고, 응답의 질문 글도 뗀 글이다 |

응답 201

```json
{
  "data": {
    "chatId": 7,
    "question": { "id": 101, "role": "USER", "status": "DONE", "content": "회의록 템플릿 저장한 거 있었지?", "…": "" },
    "answer":   { "id": 102, "role": "ASSISTANT", "status": "GENERATING", "content": "", "…": "" },
    "hasProcessingItems": false,
    "dailyLimit": { "used": 6, "limit": 30, "resetAt": "2026-12-12T15:00:00Z" }
  }
}
```

- 바로 응답한다. 답변은 뒤에서 만들고, 화면은 `answer.id`로 C-3을 2~3초마다 부른다
- 대화가 없으면 이때 만든다
- **하루 한도를 넘었으면** 에러가 아니라 201이다. `answer`가 `FAILED` + `LIMIT_EXCEEDED`로 바로 온다. 질문과 안내가 대화에 남아야 하기 때문이다
- `hasProcessingItems`는 C-1과 같다 (2절 정리 중 안내)
- 30초 안에 답변을 못 만들면 실패다. 30초가 지난 뒤 처음 부르는 C-1 · C-3에서 바로 `FAILED` + `ERROR`가 온다. 서버는 읽을 때도 판정하고 스케줄러도 돌린다
  - C-2 · C-4 · C-5도 처리하기 전에 같은 판정을 먼저 한다. 그래서 30초 넘게 멈춘 답변 때문에 C-2 · C-5가 409 `CHAT_ANSWER_IN_PROGRESS`가 되지 않는다
- 웹의 다시 불러오기 상한은 35~40초면 된다. 웹은 요청 제한 시간을 따로 길게 둘 필요가 없다 (W-04-2)

답변을 만드는 중에 외부 AI 전송 동의를 철회하면

- 동의는 답변을 만들 때 첫 외부 AI 호출(질문 벡터) 앞에서 한 번 확인한다
- 그 전에 철회했으면 외부 AI를 부르지 않는다. 답변은 `FAILED` + `ERROR`가 된다. 오류 실패라 하루 한도에 세지 않는다 (PRD CHAT-06)
- 그 뒤에 철회했으면 답변 생성까지 이어 가고 그 답변을 저장한다. 답변은 `DONE`으로 온다
- C-4(다시 묻기)도 같다

네트워크 문제로 응답을 받지 못했을 때

- 질문 행과 답변 행(만드는 중 상태)은 한 번에 만들어진다. 둘 다 있거나 둘 다 없다
- 응답을 받지 못했으면 웹은 C-1을 다시 불러 맞춘다
  - 질문이 대화에 있으면 저장된 것이다. 서버 상태대로 그린다
  - 질문이 없으면 저장되지 않은 것이다. 실패 안내를 보여 주고, [다시 시도하기]는 C-2를 다시 보낸다 (C-4가 아니다)
- 확인 없이 바로 다시 보내면 같은 질문이 두 번 생길 수 있다

에러

| HTTP | code | 언제 |
|---|---|---|
| 400 | `INVALID_INPUT` | 질문이 비었거나 너무 김 |
| 409 | `CHAT_ANSWER_IN_PROGRESS` | 만드는 중인 답변이 있음. 기다리는 동안에는 새 질문을 보낼 수 없다 |
| 409 | `CHAT_NO_SAVED_ITEM` | 저장물이 0개. 화면은 전송 버튼을 꺼 두지만 서버도 막는다. C-2에서만 난다 |

- 판정 순서: 질문 길이(400) → 약관 동의(403, 철회 포함) → 저장물 0개(409 `CHAT_NO_SAVED_ITEM`) → 만드는 중인 답변(409 `CHAT_ANSWER_IN_PROGRESS`)

### C-3. 답변 하나 다시 불러오기

`GET /api/v1/chats/current/messages/{messageId}`

응답 200

```json
{
  "data": {
    "message": { "id": 102, "role": "ASSISTANT", "status": "DONE", "content": "…", "references": [], "…": "" },
    "hasProcessingItems": false,
    "dailyLimit": { "used": 6, "limit": 30, "resetAt": "2026-12-12T15:00:00Z" }
  }
}
```

- `status`가 `GENERATING`이 아니게 되면 그만 부른다
- 답변이 `DONE`이 되면 `references`가 같이 채워져 온다
- `hasProcessingItems`는 C-1과 같다 (2절 정리 중 안내)

에러

| HTTP | code | 언제 |
|---|---|---|
| 404 | `CHAT_MESSAGE_NOT_FOUND` | 내 지금 대화의 메시지가 아님 (새 대화를 시작한 뒤 포함) |

### C-4. 다시 묻기

`POST /api/v1/chats/current/messages/{messageId}/retry`

- `messageId`는 실패한 답변의 id다. 요청 본문은 없다
- 새 메시지를 만들지 않는다. 그 답변이 `GENERATING`으로 돌아가고, 답이 오면 **같은 자리에** 보인다 (디자인 답 12/2)

응답 200: C-3과 같은 모양(`hasProcessingItems` 포함). `message.status`는 `GENERATING`

- 다시 묻는 시점에 하루 한도를 넘었으면 200이고 `message`가 `FAILED` + `LIMIT_EXCEEDED`로 온다
  - 이때 그 답변의 실패 사유가 `LIMIT_EXCEEDED`로 바뀌어 저장된다. `retryable`은 거짓이 되고 다음 날에도 다시 물을 수 없다. 같은 질문은 C-2로 새로 보낸다
- 저장물이 0개여도 막지 않는다. 찾은 것이 없으면 관련 저장물 없음 안내가 `DONE`으로 오고 하루 한도에 센다

에러

| HTTP | code | 언제 |
|---|---|---|
| 404 | `CHAT_MESSAGE_NOT_FOUND` | 내 지금 대화의 메시지가 아님 |
| 409 | `CHAT_RETRY_NOT_ALLOWED` | 대화의 마지막 메시지가 아님, `ERROR` 실패가 아님 (`retryable`이 거짓) |

- 판정 순서: 약관 동의(403, 철회 포함) → 내 지금 대화의 메시지인지(404) → 다시 물을 수 있는 답변인지(409) → 하루 한도(200, `LIMIT_EXCEEDED`)

### C-5. 새 대화 시작하기

`POST /api/v1/chats`

- 요청 본문은 없다. 지금 대화를 비운다. 지난 대화는 다시 볼 수 없다
- 하루 한도는 그대로다. 비운 대화에서 쓴 질문 수도 센다

응답 204

- 비울 대화가 없어도 204다. 동시에 두 번 와도 둘 다 204다

에러

| HTTP | code | 언제 |
|---|---|---|
| 409 | `CHAT_ANSWER_IN_PROGRESS` | 답변을 만드는 중. 화면은 버튼을 꺼 두지만 서버도 막는다 |

---

## 4. 같이 쓰는 다른 API

| API | 쓰는 곳 | 스펙 |
|---|---|---|
| `GET /api/v1/members/me` | 인사 문구의 닉네임 | [인증 · 계정 A-5](api-auth.md#a-5-내-정보) |
| 원문 열기 (저장물) | 관련 저장물을 눌러 원문을 새 탭으로 열 때. 누른 곳 값은 `CHAT`이고, 누른 답변의 `id`를 `messageId`로 함께 보낸다. 그 저장물이 확인으로 바뀐다 (PRD CHAT-02 · INSIGHT-02, 확정). 동의를 철회해도 부를 수 있다 | [컬렉션 S-4](api-collection.md#s-4-원문-열기) |
| 링크 저장 (가져오기) | 0개 화면의 [첫 링크 담기] | [가져오기 I-1](api-import.md#i-1-링크-저장) |

- 원문 열기는 웹이 새 탭을 먼저 열고 뒤에서 보낸다(`keepalive`). 실패해도 원문은 열린다 (W-01-1)

---

## 5. 정할 것

없음

<details>
<summary>정한 것</summary>

| # | 결론과 근거 | 영향 | 정한 날 |
|---|---|---|---|
| 1 | 메모를 준다. 제목 자리에 메모 글을 한 줄로 보여 주고 "메모" 뱃지를 붙인다. 근거: PRD CHAT-02 (12/4), 최종 디자인 스펙 시트 "챗봇 · 관련 저장물 · 입력창" (12/8), 서버 구현도 같음 | 관련 저장물 `title` | 12/8 |
| 2 | 한국 시간 자정이다. 저장 한도와 같은 시각이다. 근거: 서버 제안대로 구현, 이견 없음. 디자인 스펙 시트 "챗봇 · 하루 사용량 초과" (12/8), PRD 4-1 하루 한도 (12/9) | `dailyLimit.resetAt` | 12/9 |

</details>

## 6. 웹이 따르는 흐름

진입

1. C-1을 부른다. `hasSavedItems`가 거짓이면 0개 화면
2. `messages`가 비어 있으면 인사 문구, 아니면 대화를 그리고 맨 아래로 간다
3. 마지막 메시지가 `GENERATING`이면 C-3 반복으로 이어진다

질문

1. C-2를 부른다. 받은 `question`, `answer`를 대화에 붙인다. 전송 버튼과 [새 대화 시작하기]를 끈다
2. `answer.status`가 `GENERATING`이면 C-3을 2~3초마다 부른다
3. `DONE`이면 답변과 관련 저장물(`cited`가 참인 것만)을, `FAILED`면 `failCode`에 맞는 안내를 그린다. 버튼을 다시 켠다
4. C-2 응답을 받지 못했으면 C-1을 다시 불러 질문이 저장됐는지 확인한다. 없으면 실패 안내를 보여 주고, [다시 시도하기]는 C-2를 다시 보낸다 (3절 C-2)

다시 묻기

1. `retryable`인 실패 안내의 버튼을 누르면 C-4를 부른다
2. 그 말풍선을 로딩으로 바꾸고 C-3 반복으로 이어진다

동의를 철회한 동안 (PRD COMMON-03)

1. 내 정보(A-5)의 `aiTransferAgreed`가 거짓이면 C-1로 이전 대화를 그리고, 입력창과 전송 버튼을 끈다
2. [다시 시도하기]는 보여 주되, 누르면 C-4를 부르지 않고 동의 창을 띄운다
3. [새 대화 시작하기]와 관련 저장물의 원문 열기는 그대로 쓴다
4. 다시 동의한 뒤 내 정보를 다시 불러오면 바로 풀린다

---

## 7. 다음 변경 (개발 서버 반영 전)

하위호환 규칙과 배포 순서는 [가져오기 7절](api-import.md#7-다음-변경-개발-서버-반영-전)에 있다. 경로와 요청은 바뀌지 않는다.

관련 저장물에 더하는 필드

| 필드 | 설명 |
|---|---|
| `itemType` | `LINK`, `IMAGE`. 지운 저장물도 준다 |

- `IMAGE`를 누르면 원문을 열지 않고 `savedItemId`의 상세로 간다. 상세에 들어올 때 [컬렉션 7절](api-collection.md#7-다음-변경-개발-서버-반영-전) S-11을 `CHAT`과 답변의 `messageId`로 보내면 확인으로 바뀐다
- `IMAGE`의 `originalUrl`은 이미지를 여는 주소다. 지운 저장물이면 링크처럼 `null`이다. 지우지 않은 이미지는 `null`이 아니라서 지금 웹도 읽고, 누르면 이미지가 새 탭에 열린다. 화면은 이 주소를 글자로 보여 주지 않는다. 제목과 기한은 [컬렉션 7절](api-collection.md#7-다음-변경-개발-서버-반영-전)을 따른다
- C-1의 `hasSavedItems`는 그대로다. 지금도 정리 중인 저장물을 센다. 첫 화면을 챗봇으로 할지 컬렉션으로 할지 이 값으로 정할 수 있다
- `LIMIT_EXCEEDED`를 내는 토큰 상한은 채팅에 쓴 토큰만 센다. 정리에 쓴 토큰은 따로 세어, 많이 담아도 채팅은 막히지 않는다 ([가져오기 7절](api-import.md#7-다음-변경-개발-서버-반영-전))
- 질문 한도는 하루 30번 그대로다. 저장 한도와 새로 세는 때가 달라진다 ([가져오기 I-4](api-import.md#i-4-이번-주-남은-한도))
