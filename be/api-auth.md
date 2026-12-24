# API 스펙 — 인증 · 계정

- 기준: [PRD 4-5 공통](../PRD.md#4-5-공통) COMMON-01 · COMMON-03 · COMMON-04
- 서버 develop(개발 서버)의 지금 동작을 적는다. 서버 동작을 바꾸면 같은 때 고친다
- 화면 문구는 이 스펙에 적지 않는다. PRD를 따른다

---

## 공통 규칙

채팅 API 스펙([api-chat.md](api-chat.md))도 이 규칙을 따른다.

| 항목 | 내용 |
|---|---|
| 경로 | `/api/v1/...`. 웹은 Next rewrites로 같은 출처에서 부른다 (CORS 없음) |
| 인증 | `Authorization: Bearer <액세스 토큰>`. `/api/v1/auth/**`만 토큰 없이 부른다 |
| 성공 응답 | `{ "data": ... }`. 돌려줄 내용이 없으면 204 |
| 실패 응답 | `{ "code": "AUTH_UNAUTHORIZED", "message": "로그인이 필요합니다." }` |
| 시각 | UTC ISO-8601 문자열 (`2026-12-12T03:00:00Z`) |

토큰

| 토큰 | 형식 | 유효 기간 | 보관 (웹) |
|---|---|---|---|
| 액세스 토큰 | JWT | 30분 | localStorage |
| 리프레시 토큰 | 무작위 문자열 | 14일 (PRD COMMON-01). 재발급할 때마다 새로 받는다 | Next 서버가 웹 도메인의 httpOnly 쿠키로 |

공통 에러

| HTTP | code | 언제 | 웹이 할 일 |
|---|---|---|---|
| 400 | `INVALID_INPUT` | 요청 값이 올바르지 않음. 숫자여야 하는 경로 · 쿼리 값이 숫자가 아님, 이름으로 받는 값(카테고리, 약관 종류, 탈퇴 사유, 목록 `filter`)에 숫자나 숫자 문자열을 보냄, 요청 본문 문자열에 NUL 문자(U+0000)가 있음도 같다 | |
| 401 | `AUTH_TOKEN_EXPIRED` | 액세스 토큰 만료 | 재발급을 한 번 부르고 원래 요청을 다시 보낸다 |
| 401 | `AUTH_UNAUTHORIZED` | 토큰 없음 · 위조 · 탈퇴한 회원의 토큰 | 로그인 화면으로 |
| 401 | `AUTH_INVALID_REFRESH_TOKEN` | 리프레시 토큰을 쓸 수 없음 | 로그인 화면으로 (`/login?next=`) |
| 403 | `AUTH_TERMS_AGREEMENT_REQUIRED` | 필수 약관 동의가 남았거나 외부 AI 전송 동의를 철회한 회원이 외부 AI로 보내는 동작을 부름 (A-7, PRD COMMON-03) | 두 경우가 같은 코드다. 화면은 이 코드가 아니라 A-5로 정한다 (A-5 웹이 보는 순서). 철회 전용 코드는 두지 않는다 (3절 1번) |
| 404 | `RESOURCE_NOT_FOUND` | 없는 경로. 없는 저장물 · 메시지는 문서마다 따로 둔 코드다(`ITEM_NOT_FOUND`, `CHAT_MESSAGE_NOT_FOUND`). 토큰 없이 부르면 401이 먼저다 | |
| 500 | `INTERNAL_ERROR` | 서버 오류 | |

- 지원하지 않는 메서드(405) · 본문 형식(415)처럼 서버가 요청을 받지 않은 경우도 code는 `INVALID_INPUT`이고, HTTP 상태는 그 상태 코드다

---

## 1. API 목록

| # | 메서드 · 경로 | 하는 일 |
|---|---|---|
| A-1 | `POST /api/v1/auth/kakao/login` | 카카오 로그인 · 가입 |
| A-2 | `POST /api/v1/auth/reissue` | 토큰 재발급 |
| A-3 | `POST /api/v1/auth/logout` | 로그아웃 |
| A-4 | `POST /api/v1/members/me/terms-agreements` | 약관 동의 |
| A-5 | `GET /api/v1/members/me` | 내 정보 (인사 문구, 계정 정보) |
| A-6 | `GET /api/v1/members/me/terms-agreements` | 약관 동의 상태 |
| A-7 | `DELETE /api/v1/members/me/terms-agreements/{type}` | 동의 철회 |
| A-8 | `DELETE /api/v1/members/me` | 회원 탈퇴 |
| A-10 | `POST /api/v1/auth/apple/login` | 애플 로그인 · 가입 (개발 서버 반영 전) |
| A-11 | `POST /api/v1/auth/apple/notifications` | 애플이 보내는 서버 알림 (개발 서버 반영 전) |

---

## 2. 상세

### A-1. 카카오 로그인

`POST /api/v1/auth/kakao/login` (토큰 없이)

요청

```json
{
  "code": "카카오가 넘겨준 인가 코드",
  "redirectUri": "https://check-out.dev/auth/kakao/callback"
}
```

| 필드 | 필수 | 설명 |
|---|---|---|
| `code` | 예 | 카카오가 웹 콜백 주소로 넘겨준 인가 코드 |
| `redirectUri` | 예 | 웹이 인가 코드를 받은 콜백 주소. 서버 허용 목록에 있어야 한다 |

응답 200

```json
{
  "data": {
    "memberId": 12,
    "newMember": true,
    "termsAgreementRequired": true,
    "accessToken": "...",
    "accessTokenExpiresAt": "2026-12-12T03:30:00Z",
    "refreshToken": "...",
    "refreshTokenExpiresAt": "2026-12-26T03:00:00Z"
  }
}
```

| 필드 | 설명 |
|---|---|
| `newMember` | 이번 로그인으로 가입했는지 |
| `termsAgreementRequired` | 참이면 약관 동의 화면을 띄우고 A-4를 부른다 |

에러

| HTTP | code | 언제 |
|---|---|---|
| 400 | `AUTH_INVALID_OAUTH_CODE` | 인가 코드를 쓸 수 없음 (만료, 이미 씀, 콜백 주소 불일치) |
| 400 | `AUTH_REDIRECT_URI_NOT_ALLOWED` | `redirectUri`가 허용 목록에 없음. 글자 그대로 같아야 한다. message: "허용하지 않은 로그인 주소입니다." |
| 503 | `AUTH_OAUTH_UNAVAILABLE` | 카카오에 연결할 수 없음 (카카오 서버 오류 · 응답 시간 초과 · 앱 정보 오류(카카오 401)) |
| 503 | `AUTH_OAUTH_RATE_LIMITED` | 카카오 호출 한도를 넘음 |

허용 목록

- 환경별 허용 목록을 환경변수 `KAKAO_ALLOWED_REDIRECT_URIS`(쉼표로 구분)로 둔다. 요청의 값이 목록에 있을 때만 그 값으로 교환한다. 그래서 로컬 웹에서 dev 서버로도 로그인할 수 있다 (W-09-3)

| 환경 | 허용 목록 |
|---|---|
| dev 서버 | `http://localhost:3000/auth/kakao/callback`, `https://dev.check-out.dev/auth/kakao/callback` |
| 운영 서버 | `https://check-out.dev/auth/kakao/callback` |

- 카카오 앱은 환경마다 따로 쓴다. dev 서버는 checkout-dev(1660446), 운영 서버는 CheckOut(1685364)이다. 각 앱의 REST API 키 '카카오 로그인 리다이렉트 URI'에 위 표의 그 환경 주소를 등록한다
- 동의항목은 두 앱이 같다: 닉네임 필수, 프로필 사진 사용 안 함. 이메일은 운영 앱만 선택 동의다. checkout-dev는 비즈 앱이 아니라 이메일을 받을 수 없어 dev에서는 `email`이 늘 `null`이다

### A-2. 토큰 재발급

`POST /api/v1/auth/reissue` (토큰 없이)

요청

```json
{ "refreshToken": "..." }
```

응답 200: A-1 응답에서 `memberId`, `newMember`, `termsAgreementRequired`를 뺀 토큰 네 필드

에러

| HTTP | code | 언제 |
|---|---|---|
| 401 | `AUTH_INVALID_REFRESH_TOKEN` | 만료, 로그아웃함, 탈취 감지로 지워짐, 발급한 적 없음, 탈퇴한 회원 |

동작

- 탈퇴한 회원의 토큰이면 시간과 상관없이 그 회원의 토큰을 모두 지우고 401이다. 아래 판정보다 먼저 본다
- 쓴 리프레시 토큰은 폐기되고 새 토큰 쌍을 준다. 웹은 받은 리프레시 토큰으로 쿠키를 바꾼다
- 폐기된 토큰이 **30초 안에** 다시 오면 동시 재발급으로 보고 새 토큰 쌍을 준다
- 30초가 지나서 오면 탈취로 본다
  - 그 토큰이 속한 로그인 묶음만 지운다. 다른 기기의 로그인은 유지된다 (W-09-4)

### A-3. 로그아웃

`POST /api/v1/auth/logout` (토큰 없이)

요청

```json
{ "refreshToken": "..." }
```

응답 204. 모르는 토큰이어도 204다. 그 리프레시 토큰만 지워지고, 다른 기기의 로그인은 유지된다. 이미 받은 액세스 토큰은 만료될 때까지 쓸 수 있고 웹이 지운다. `refreshToken`이 없거나 빈 문자열이면 400 `INVALID_INPUT`이다.

### A-4. 약관 동의

`POST /api/v1/members/me/terms-agreements`

요청

```json
{ "termsTypes": ["SERVICE", "PRIVACY", "AI_TRANSFER"] }
```

| 값 | 약관 | 필수 |
|---|---|---|
| `SERVICE` | 서비스 이용약관 | 예 |
| `PRIVACY` | 개인정보 수집 · 이용 동의 | 예 |
| `AI_TRANSFER` | 외부 AI 전송 동의 | 예 |

- PRD COMMON-03의 "[필수] 만 18세 이상이에요"는 서버로 보내지 않는다. `termsTypes`에 값이 없고 서버에 기록도 남지 않는다. 화면에서만 확인한다

응답 204

에러

| HTTP | code | 언제 |
|---|---|---|
| 400 | `INVALID_INPUT` | `termsTypes`가 없거나 빈 배열임. 모르는 값이 섞임 |
| 400 | `AUTH_REQUIRED_TERMS_NOT_AGREED` | 아직 동의하지 않은 필수 약관이 요청에 빠짐 |

- 이미 동의한 약관은 다시 기록하지 않는다
- 필수 약관 셋에 모두 동의해야 가입이 끝난다 (PRD COMMON-03)
  - `AI_TRANSFER`가 빠지면 400이다. 가입은 끝나지 않고, 다음 로그인 때도 `termsAgreementRequired`가 참이다
  - 이미 가입했지만 `AI_TRANSFER` 동의 기록이 없는 회원도 `termsAgreementRequired`가 참이 된다. 약관 화면에서 다시 동의한다
- 철회(A-7)한 뒤 다시 동의할 때도 이 API에 `AI_TRANSFER`를 보낸다
  - 철회한 회원은 가입을 마친 회원이다. `AI_TRANSFER` 없이 보내도 400이 아니다

### A-5. 내 정보

`GET /api/v1/members/me`

쓰는 화면: 채팅 인사 문구의 닉네임, 마이페이지, 계정 정보. 앱을 다시 열었을 때 약관 동의가 남았는지, 외부 AI 전송 동의를 철회했는지도 여기서 안다.

응답 200

```json
{
  "data": {
    "memberId": 12,
    "nickname": "나현",
    "loginProvider": "KAKAO",
    "email": "hy****@kakao.com",
    "joinedAt": "2026-12-12T03:00:00Z",
    "termsAgreementRequired": false,
    "aiTransferAgreed": true
  }
}
```

| 필드 | 설명 |
|---|---|
| `nickname` | 가입할 때 받은 카카오 닉네임. 그 뒤 카카오에서 바꿔도 따라 바뀌지 않는다. 카카오가 닉네임을 주지 않으면 "회원"이고, 30자를 넘으면 30자까지만 둔다 |
| `loginProvider` | 로그인 방식. 지금은 `KAKAO` |
| `email` | 가린 카카오 이메일. `@` 앞은 두 글자만 남기고 `****`로 바꾼다 (3절 8번). 원본 이메일은 싣지 않는다. 카카오 이메일이 없으면 `null`. 가입할 때 받은 값이라, 가입한 뒤 카카오에서 이메일 제공에 동의하거나 이메일을 바꿔도 따라 바뀌지 않는다 |
| `joinedAt` | 가입 시각. 화면은 날짜로 보여 준다 |
| `termsAgreementRequired` | 로그인 응답과 같은 뜻. 지금 버전에 동의하지 않은 필수 약관이 있으면 참이다. 참이면 화면 전체를 막고 약관 동의 화면을 띄운다. 외부 AI 전송 동의 기록이 없으면 참이다. 동의했다가 철회한 것만으로는 참이 되지 않는다. 약관 버전이 바뀌었을 때는 아래 표와 3절 9번 |
| `aiTransferAgreed` | 외부 AI 전송에 동의한 상태인지. `AI_TRANSFER` 지금 버전의 마지막 기록이 동의일 때만 참이다. 기록이 없거나 철회했으면 거짓이다. 거짓만으로는 철회인지 알 수 없다 (아래 웹이 보는 순서). A-6의 `AI_TRANSFER` `agreed`와 같은 기준이다 |

- 가입을 마친 회원(`termsAgreementRequired` 거짓)에서 웹은 `aiTransferAgreed`로 막은 버튼의 동의 창과 채팅 입력창 비활성을 정한다 (PRD COMMON-03)
- 이메일이 `null`이면 화면은 "제공된 이메일 없음"을 보여 준다 (PRD COMMON-04)

애플 회원 (개발 서버 반영 전, 서버 #358)

| 필드 | 값 |
|---|---|
| `loginProvider` | `APPLE` |
| `nickname` | 가입할 때 A-10의 `name`으로 받은 이름. 앞뒤 공백을 빼고 30자까지만 둔다. 받지 못했으면 "회원"이다 |
| `email` | 가입할 때 애플이 준 이메일을 카카오와 같은 방식으로 가린 값. 사용자가 이메일을 숨기면 애플이 만든 전달용 주소(`@privaterelay.appleid.com`)다. 애플이 주지 않으면 `null` |

- `APPLE`을 읽는 웹을 먼저 배포한 뒤 애플 로그인 버튼을 연다. 지금 운영 웹은 `KAKAO`만 받아, 애플 회원이면 이 응답 전체를 실패로 처리한다. 마이페이지뿐 아니라 내 정보를 먼저 확인하는 채팅 · 컬렉션 화면도 막힌다

웹이 보는 순서

`termsAgreementRequired`를 먼저 본다. 거짓일 때만 `aiTransferAgreed`로 철회인지 본다.

| `termsAgreementRequired` | `aiTransferAgreed` | 회원 상태 | 외부 AI 전송 | 웹 |
|---|---|---|---|---|
| 참 | 보지 않는다 | 필수 약관 동의가 남음 | 불가 | 약관 동의 화면 → A-4 |
| 거짓 | 참 | 가입 완료, 동의함 | 가능 | 그대로 쓴다 |
| 거짓 | 거짓 | 가입 완료, 철회함 | 불가 | 철회 상태로 그린다 (A-7) |

- 외부 AI 전송 동의 기록이 없는 회원은 첫 줄이다. `aiTransferAgreed`는 거짓이지만 철회가 아니다
- 서버는 필수 약관 동의가 남은 회원도 외부 AI로 보내는 API만 403으로 막는다. 목록 · 상세 같은 보기 API는 응답한다. 화면 전체를 막는 것은 웹이 한다
- 외부 AI로 보내는 API에서 403 `AUTH_TERMS_AGREEMENT_REQUIRED`를 받으면 A-5를 다시 부른다. `termsAgreementRequired`가 참이면 약관 동의 화면으로 보낸다. 로그인 상태가 이어지던 기존 회원이 여기에 해당한다

버전이 오를 때

지금 버전은 셋 다 `1`이다. 버전이 바뀌면 다시 동의를 받는다 (3절 9번). 철회한 회원에게는 그 약관 버전이 바뀌어도 약관 화면을 띄우지 않는다 (PRD COMMON-03).

| 버전이 오른 약관 | 회원 | `termsAgreementRequired` | `aiTransferAgreed` | 외부 AI 전송 |
|---|---|---|---|---|
| `SERVICE` · `PRIVACY` | 모든 회원 (철회한 회원 포함) | 참 | 그대로 | 다시 동의할 때까지 불가 |
| `AI_TRANSFER` | 동의한 회원 | 참 | 거짓 | 다시 동의할 때까지 불가 |
| `AI_TRANSFER` | 철회한 회원 | 거짓 | 거짓 | 불가. 철회 상태 그대로다 |

- 철회했는지는 버전과 관계없이 본다. 예전 버전에서 철회한 회원은 버전이 올라도 철회 상태다
- 철회한 회원이 다시 동의하면 지금 버전으로 기록한다

### A-6. 약관 동의 상태

`GET /api/v1/members/me/terms-agreements`

쓰는 화면: 개인정보 및 데이터 관리 (동의 상태, 동의한 날)

응답 200

```json
{
  "data": {
    "agreements": [
      { "type": "SERVICE", "required": true, "version": "1", "agreed": true, "agreedAt": "2026-12-12T03:00:00Z" },
      { "type": "PRIVACY", "required": true, "version": "1", "agreed": true, "agreedAt": "2026-12-12T03:00:00Z" },
      { "type": "AI_TRANSFER", "required": true, "version": "1", "agreed": true, "agreedAt": "2026-12-12T03:00:00Z" }
    ]
  }
}
```

| 필드 | 설명 |
|---|---|
| `required` | 가입할 때 필수로 받는 약관인지 (A-4) |
| `version` | 지금 받는 약관 버전 |
| `agreed` | 지금 버전에 동의한 상태인지. 동의 기록이 없거나 철회했으면 `false`다. `AI_TRANSFER`는 A-5 `aiTransferAgreed`와 같은 기준이다 |
| `agreedAt` | 지금 버전에 마지막으로 동의한 시각. 동의 기록이 없으면 `null`. 철회한 뒤에도 마지막으로 동의한 시각이 남는다 |

- 보내는 정보와 보내는 곳은 PRD COMMON-03을 따른다. 고정 문구라 화면이 갖는다

### A-7. 동의 철회

`DELETE /api/v1/members/me/terms-agreements/{type}`

응답 204

에러

| HTTP | code | 언제 |
|---|---|---|
| 400 | `INVALID_INPUT` | `{type}`이 `AI_TRANSFER`가 아님. 모르는 종류도 같다 |

- 철회할 수 있는 것은 `AI_TRANSFER`뿐이다
- 이미 철회한 상태여도 204다. 다시 기록하지 않는다
- 동의한 적이 없는 회원이 불러도 204다. 기록하지 않고, 가입은 끝나지 않은 그대로다 (`termsAgreementRequired` 참)

정책 (PRD COMMON-03)

- 외부 AI 전송 동의를 철회해도 로그인은 된다. 외부 AI로 보내는 동작만 막고, 이미 있는 저장물과 대화는 볼 수 있다
- 철회한 회원은 가입을 마친 회원이다. 약관 동의 화면을 다시 띄우지 않는다
- 막는 것과 그대로 쓰는 것은 PRD COMMON-03의 목록을 따른다
  - 막는 것: 새 저장, 채팅 질문, 정리, 메모 쓰기 · 고치기 · 지우기, 카테고리 직접 고르기, 재분류 요청, 정리 실패 [다시 정리하기], 채팅 [다시 시도하기]
  - 그대로 쓰는 것: 저장물 목록 · 상세 보기, 원문 열기, 북마크, 삭제, 이전 대화 보기, [새 대화 시작하기]
- 계정, 저장한 정보, 대화는 그대로 둔다
- 탈퇴(A-8)와 다르다. 탈퇴는 계정이 없어진다

서버 동작

- `AI_TRANSFER`가 필수인지는 A-4
- 철회한 동안 막는 것의 API만 403 `AUTH_TERMS_AGREEMENT_REQUIRED`로 막는다. 철회 전용 코드는 없다 (3절 1번). 그대로 쓰는 것의 API는 철회해도 그대로 응답한다
- 내 정보(A-5)의 `aiTransferAgreed`가 거짓이 된다. `termsAgreementRequired`는 거짓 그대로다
- 정리 중이던 저장물은 외부 AI를 부르기 전에 멈추고 "정리 전"으로 돌아간다
- 만드는 중이던 답변도 외부 AI를 부르기 전에 동의를 확인한다. 이미 부른 호출의 결과는 저장한다 ([채팅 C-2](api-chat.md#c-2-질문-보내기))
- 동의와 철회를 순서대로 쌓고, 종류별 마지막 기록이 지금 상태다

다시 동의하면

- 다시 동의는 A-4로 받는다
- 웹은 다시 동의한 뒤 내 정보(A-5)를 다시 불러오면 바로 풀린다
- 서버는 "정리 전"으로 멈춘 저장물을 이어서 정리한다

### A-8. 회원 탈퇴

`DELETE /api/v1/members/me`

요청

```json
{ "reasons": ["CHAT_HARD_TO_FIND", "USE_LESS_THAN_EXPECTED"] }
```

| 필드 | 필수 | 설명 |
|---|---|---|
| `reasons` | 예 | 탈퇴 사유 코드. 하나 이상이고, 여러 개를 고를 수 있다 (PRD COMMON-04) |

| 값 | 사유 (PRD COMMON-04 순서) |
|---|---|
| `ITEMS_POORLY_ORGANIZED` | 정보가 잘 정리되지 않음 |
| `CHAT_HARD_TO_FIND` | 채팅으로 찾기 어려움 |
| `ANSWER_INACCURATE` | 답변이 정확하지 않음 |
| `USE_LESS_THAN_EXPECTED` | 자주 쓰지 않게 됨 |
| `USING_OTHER_SERVICE` | 다른 서비스를 씀 |
| `OTHER` | 기타 |

응답 204

에러

| HTTP | code | 언제 |
|---|---|---|
| 400 | `INVALID_INPUT` | `reasons`가 없거나 빈 배열임. `null`이나 모르는 코드가 섞임 |
| 503 | `AUTH_OAUTH_UNAVAILABLE` | 카카오 연결 끊기에 실패함 |
| 503 | `AUTH_OAUTH_RATE_LIMITED` | 카카오 호출 한도를 넘음 |

- 503이면 아무것도 바뀌지 않는다. 같은 요청을 다시 보낼 수 있다. 화면은 탈퇴 실패 화면이다 (PRD COMMON-04)
- 카카오 연결을 끊고, 모든 기기의 리프레시 토큰을 지운다
- 탈퇴하면 남은 액세스 토큰도 바로 401 `AUTH_UNAUTHORIZED`다
- 같은 회원의 탈퇴 요청이 동시에 와도 한 번만 처리한다
  - 늦은 요청이 먼저 온 요청의 탈퇴가 끝나기 전에 회원 확인을 지났으면 204다
  - 먼저 온 요청의 탈퇴가 끝난 뒤에 회원 확인을 하면 401 `AUTH_UNAUTHORIZED`다 (탈퇴한 회원의 토큰)
- 사유는 계정과 연결하지 않고 따로 저장한다 (PRD COMMON-04). 개발 서버에는 아직 반영 전이라 지금은 행동 이벤트로 남는다 (서버 #289). 사유를 저장하지 못해도 탈퇴는 성공이다
- 계정 · 저장물 · 대화는 30일 보관한 뒤 지운다 (PRD COMMON-04). 지금은 보관만 하고, 30일 뒤 지우는 동작은 아직 없다 (서버 #190)
- 같은 카카오 계정으로 다시 로그인하면 새 회원으로 가입된다 (A-1 `newMember`가 참). 예전 저장물과 대화는 보이지 않는다
- 탈퇴한 날 같은 카카오 계정으로 다시 가입한 회원의 하루 한도는 예전 회원 모두가 그날 쓴 만큼 이어서 센다 (PRD COMMON-04)
  - 저장 · 다시 정리 · 재분류 · 질문 한도와 토큰 상한(정리 실패 `DAILY_LIMIT`, 채팅 `LIMIT_EXCEEDED`)이 해당한다
  - 한도를 주는 응답의 `used`와, 한도로 끄는 버튼 상태(S-3 다시 정리 · 재분류, 카드의 `retryable`)도 이어 센 값으로 정한다

애플 회원 (개발 서버 반영 전, 서버 #358)

- 애플 연결도 끊는다. 카카오와 달리 **연결 끊기에 실패해도 탈퇴하고 204다**. 애플 문제로 탈퇴를 못 하게 두지 않는다. 위 표의 503은 카카오 회원에게만 해당한다
  - 이때는 나중에 다시 끊을 수 있게 애플 토큰을 남긴다. 다시 끊는 작업은 아직 없다
- 같은 애플 계정으로 다시 로그인하면 새 회원으로 가입된다. 탈퇴한 날의 하루 한도를 이어서 세는 것도 카카오와 같다

### A-10. 애플 로그인

개발 서버 반영 전이다 (서버 #358). PRD에는 아직 애플 로그인이 없다. 버튼과 문구는 PRD에 들어간 뒤 따른다.

`POST /api/v1/auth/apple/login` (토큰 없이)

요청

```json
{
  "code": "애플이 넘겨준 인가 코드",
  "redirectUri": "https://check-out.dev/auth/apple/callback",
  "name": "홍길동"
}
```

| 필드 | 필수 | 설명 |
|---|---|---|
| `code` | 예 | 애플이 웹 콜백 주소로 넘겨준 인가 코드. 한 번만 쓸 수 있고 5분 안에 써야 한다. 2,048자까지 |
| `redirectUri` | 예 | 웹이 인가 코드를 받은 콜백 주소. 애플 인가 요청에 쓴 값과 같고 서버 허용 목록에 있어야 한다. 2,048자까지 |
| `name` | 아니오 | 사용자 이름. 성과 이름을 한 줄로 합쳐 보낸다. 100자까지 |

응답 200: A-1과 같다. 처음 보는 애플 계정이면 가입시킨다

이름

- 애플은 이름을 첫 로그인 때만 콜백으로 준다. 두 번째부터는 `name`을 빼고 보낸다
- 첫 로그인이 실패하면 애플이 이름을 다시 주지 않는다. **웹이 이름을 보관했다가 다음 로그인 요청에 다시 보낸다.** 보내지 않으면 닉네임이 "회원"으로 가입된다
- 가입할 때만 쓴다. 이미 가입한 회원이 보내도 닉네임은 바뀌지 않는다

에러

| HTTP | code | 언제 |
|---|---|---|
| 400 | `INVALID_INPUT` | `code`나 `redirectUri`가 없거나 빈 문자열임. 길이를 넘음 |
| 400 | `AUTH_INVALID_OAUTH_CODE` | 인가 코드를 쓸 수 없음 (만료, 이미 씀, 콜백 주소 불일치). 애플이 준 신원 정보를 확인할 수 없음 |
| 400 | `AUTH_REDIRECT_URI_NOT_ALLOWED` | `redirectUri`가 허용 목록에 없음. 글자 그대로 같아야 한다 |
| 401 | `AUTH_UNAUTHORIZED` | 로그인하는 사이 같은 회원의 탈퇴가 끝남 |
| 503 | `AUTH_OAUTH_UNAVAILABLE` | 애플에 연결할 수 없음 (애플 서버 오류 · 응답 시간 초과 · 앱 정보 오류) |
| 503 | `AUTH_OAUTH_RATE_LIMITED` | 애플 호출 한도를 넘음 |

- 실패하면 같은 `code`로 다시 부르지 않는다. 애플 로그인을 처음부터 다시 한다

허용 목록

- 환경변수 `APPLE_ALLOWED_REDIRECT_URIS`(쉼표로 구분)로 둔다. 애플 콘솔에 등록한 Return URL과 같아야 한다

| 환경 | 허용 목록 |
|---|---|
| dev 서버 | `https://dev.check-out.dev/auth/apple/callback` |
| 운영 서버 | `https://check-out.dev/auth/apple/callback` |

- 애플은 `localhost`와 `http` 주소를 받지 않는다. 그래서 로컬 웹에서는 애플 로그인을 끝까지 해 볼 수 없다
- 애플의 웹 로그인용 client_id(Services ID)는 환경마다 다르다. 웹의 인가 요청과 서버가 같은 값을 쓴다

### A-11. 애플 서버 알림

개발 서버 반영 전이다 (서버 #358).

`POST /api/v1/auth/apple/notifications` (토큰 없이)

애플이 부른다. 웹 · 앱은 부르지 않는다. 사용자가 애플 쪽에서 우리 서비스 연결을 끊거나 애플 계정을 지웠을 때 온다.

요청

```json
{ "payload": "애플이 서명한 JWT" }
```

응답 200, 본문 없음. 애플은 200이 아니면 같은 알림을 다시 보낸다

| 알림 | 서버가 하는 일 |
|---|---|
| `consent-revoked` 연결 끊음 | 그 회원을 모든 기기에서 로그아웃시킨다. 같은 애플 계정으로 다시 로그인하면 이어서 쓴다 (3절 정할 것) |
| `account-deleted` 애플 계정 삭제 | 탈퇴로 처리한다. 다시 로그인할 방법이 없기 때문이다. 결과는 A-8과 같다 (사유는 3절 정할 것) |
| `email-disabled` · `email-enabled` 이메일 전달 변경 | 바꾸지 않는다 |
| 모르는 알림, 모르는 사용자, 이미 탈퇴한 회원 | 바꾸지 않는다 |

- 로그아웃 · 탈퇴한 회원의 화면은 다음 재발급(A-2)이나 요청에서 401을 받아 로그인 화면으로 간다. 로그아웃은 이미 받은 액세스 토큰이 만료될 때까지(최대 30분) 그대로 쓸 수 있다
- 같은 알림이 다시 올 수 있다. 그사이 다시 로그인한 회원은 또 로그아웃된다. 알림이 생긴 뒤의 로그인은 지우지 않게 하는 것은 후속이다

에러

| HTTP | code | 언제 |
|---|---|---|
| 400 | `INVALID_INPUT` | `payload`가 없거나 빈 문자열임. 10,000자를 넘음 |
| 400 | `AUTH_INVALID_OAUTH_CODE` | 애플이 서명한 알림이 아님. 우리 앱에 보낸 알림이 아님 |
| 503 | `AUTH_OAUTH_UNAVAILABLE` · `AUTH_OAUTH_RATE_LIMITED` | 애플 공개 키를 받지 못해 확인할 수 없음 |

- 실제 알림의 받는 쪽 값(`aud`)이 웹 로그인용 client_id와 같은지는 애플 문서에 없다. 다르면 알림이 모두 400이 된다. 운영에 내보내기 전에 개발 서버에서 실제 알림으로 확인한다

---

## 3. 정할 것

열린 질문의 원본은 PRD다(6절과 본문의 `결정 필요`). 여기에는 이 API에 걸린 것만 둔다.

- `consent-revoked`를 받으면 로그아웃만 할지 (A-11). 서버 제안은 로그아웃만 하는 것이다
- `account-deleted`로 탈퇴할 때 탈퇴 사유를 어떻게 할지 (A-11). 사용자가 고를 수 없다. 서버 제안은 남기지 않는 것이다
- 같은 사람이 카카오와 애플로 따로 가입했을 때 (A-10). 서버 제안은 서로 다른 회원으로 두는 것이다. 저장물과 대화는 합치지 않는다

<details>
<summary>정한 것</summary>

| # | 결론과 근거 | 영향 | 정한 날 |
|---|---|---|---|
| 1 | 철회 전용 403 코드는 두지 않는다. 철회와 필수 약관 동의 남음 모두 `AUTH_TERMS_AGREEMENT_REQUIRED` 하나다. 웹은 A-5의 `termsAgreementRequired`가 거짓일 때 `aiTransferAgreed`로 철회인지 구분한다. 근거: 서버 제안대로 구현, 이견 없음 (#128, #169) | A-5, A-7, 채팅 C-2 · C-4 | 12/9 |
| 2 | 탈퇴할 때까지 보관한다. 접속하지 않은 기간으로 지우지 않는다. 근거: PRD COMMON-03 (12/4) | 테이블 변경 없음 | 12/4 |
| 3 | 선택 동의로 받는다. 운영 카카오 앱을 비즈 앱으로 전환해 설정했다. 동의하지 않은 회원은 `null`이다. 근거: PRD COMMON-01 (12/4) | A-5 | 12/8 |
| 4 | 이용약관 · 개인정보 처리방침 본문은 웹 정적 페이지(`/terms`, `/privacy-policy`)에 둔다. 근거: 웹 구현 (웹 #63) | 서버 API 없음 | 12/7 |
| 5 | 필수다. 하나 이상 고르고, 사유는 "기타"를 더해 여섯 가지다. 근거: PRD COMMON-04 (공-12) | A-8 | 12/4 |
| 6 | 30일 보관한 뒤 지운다. 다시 로그인하면 새 회원으로 가입되고, 예전 저장물과 대화는 보이지 않는다. 근거: PRD COMMON-04 (공-10) | A-8 | 12/4 |
| 7 | 탈퇴 실패 화면. 근거: PRD COMMON-04 (12/3 디자인 시안) | A-8 | 12/3 |
| 8 | 서버가 가려서 준다. `@` 앞은 두 글자만 남기고 `****`로 바꾼다. 원본 이메일은 응답에 싣지 않는다. 근거: 서버 제안대로 구현, 이견 없음 (#128) | A-5 `email` | 12/9 |
| 9 | 받는다. 이미 가입한 회원도 약관 화면에서 다시 동의한다. 로그인이 이어지던 회원은 다음에 들어올 때 A-5로 안다. 이때 `termsAgreementRequired`가 참이 된다. 외부 AI 전송 동의를 철회한 회원에게 그 약관 버전이 바뀌어도 약관 화면을 띄우지 않는다. 근거: PRD COMMON-03 (12/4, 철회한 회원과 다시 동의하는 때는 12/23) | A-1, A-5 | 12/4 |
| 10 | 외부 AI를 부르기 전에 동의를 확인한다. 이미 부른 호출의 결과는 저장한다. 근거: 서버 결정, 웹 공유 (12/2) | A-7, 채팅 C-2 · C-4 | 12/2 |
| 12 | 애플 연결 끊기에 실패해도 탈퇴는 끝낸다. 카카오는 그대로 실패로 둔다. 근거: 서버 결정 (서버 #358) | A-8 | 12/24 |
| 13 | 애플 계정을 지웠다는 알림이 오면 탈퇴로 처리한다. 근거: 서버 결정 (서버 #358) | A-11 | 12/24 |

</details>

---

## 4. 웹이 따르는 흐름

로그인

1. 웹이 카카오 로그인 페이지로 보낸다. 콜백 주소는 웹의 `/auth/kakao/callback`
2. 웹이 인가 코드를 받아 A-1을 부른다 (`code`, `redirectUri`)
3. `termsAgreementRequired`가 참이면 약관 화면 → A-4
4. 채팅 탭으로 들어가 A-5로 닉네임을 받는다

애플 로그인 (개발 서버 반영 전)

1. 웹이 `state`를 쿠키에 담고 애플 로그인 페이지로 보낸다. 콜백 주소는 웹의 `/auth/apple/callback`
2. 애플이 콜백을 폼 POST로 부른다. 다른 사이트에서 온 POST에도 쿠키가 실려야 해서 `state` 쿠키는 `SameSite=None; Secure`다
3. 웹이 `state`를 확인하고 A-10을 부른다 (`code`, `redirectUri`, 첫 로그인이면 `name`). 우리가 시작한 로그인인지는 서버가 아니라 웹이 확인한다
4. 그 뒤는 카카오 로그인 3번부터와 같다

토큰 만료

1. API가 401 `AUTH_TOKEN_EXPIRED`를 준다
2. 웹이 A-2를 한 번 부른다. 같은 탭에서 401이 여러 개 와도 재발급 요청은 하나로 묶는다
3. 새 액세스 토큰으로 원래 요청을 한 번 다시 보낸다
4. A-2가 401 `AUTH_INVALID_REFRESH_TOKEN`이면 로그인 화면으로 보낸다

---

앱 (W-09-2)

- 앱 첫 단계는 웹뷰로 웹을 띄운다. 위 흐름과 API를 그대로 쓰고, 서버에 앱 전용 API는 없다
- 애플 로그인도 웹뷰 안에서 웹 로그인을 쓴다. 앱이 `appleid.apple.com`을 웹뷰 안에서 열어야 하고, 새 앱 빌드가 필요하다
- 나중에 카카오 SDK 로그인을 붙이면 카카오 토큰을 받는 로그인 입력이 하나 더 필요하다. 응답 모양은 A-1과 같게 한다. 지금은 만들지 않는다

