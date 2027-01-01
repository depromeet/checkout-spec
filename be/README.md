# be

서버 API 스펙이다. 웹 파트가 이 문서를 보고 구현한다.

- 기능의 원본은 [PRD.md](../PRD.md)다. 스펙과 PRD가 어긋나면 PRD가 기준이다
- 서버 develop(개발 서버)의 지금 동작을 적는다. 서버 동작을 바꾸면 같은 때 이 문서도 고친다
  - 본문의 다음 동작은 운영 서버에 아직 나가지 않았다. 배포 순서는 [가져오기 7절](api-import.md#배포-순서)에 있다
    - 링크 저장 한도 일주일 500개(운영은 하루 20개), I-4의 `saveByType` · `imageBatchMax`
    - 인스타그램 게시물 · 릴스 정리
    - 정리 실패 · 분류 못 함을 기타로 저장. 다시 정리에 성공하면 AI가 고른 기타를 새 카테고리로 바꿈(운영은 그대로 둠)
    - 컬렉션의 S-12 · S-13 · S-15
    - S-1 · S-2 · S-3과 저장물 카드에 더한 값: S-1 `categories` · `inProgressCount` · `attentionCount`, S-2 `counts`와 거르기, `includeUnfinished`, S-3 `summary` · `contentUnreadable`, 카드의 `category` · `processStatus` · `classifying` · `retrying`
    - S-11 `entryPath`의 `CATEGORY` · `BOOKMARK` · `ATTENTION` · `DUPLICATE`. 운영에 보내면 204이고 기록만 남지 않는다
  - 이미지 API(I-10 · I-11)는 운영에도 있지만 기본값이 꺼짐이다
- 서버 파트만 고친다. 다른 파트는 바꿀 것을 PRD 열린 질문이나 서버 파트 요청으로 남긴다

## 문서 목록

| 문서 | 도메인 |
|---|---|
| [api-auth.md](api-auth.md) | 인증 · 계정 |
| [api-import.md](api-import.md) | 가져오기 |
| [api-collection.md](api-collection.md) | 컬렉션 · 저장물 상세 |
| [api-chat.md](api-chat.md) | 채팅 |

## 개발용 API

개발 서버에만 있다. 서비스 기능이 아니라 테스트용이고, 운영(prod 프로필)에만 경로가 없다(`@Profile("!prod")`). 개발 서버 Swagger의 "개발용" 태그에서 부를 수 있다.

| # | 메서드 · 경로 | 하는 일 |
|---|---|---|
| D-1 | `POST /api/v1/dev/members/me/daily-limits/reset` | 내 한도를 처음으로 되돌림 |

D-1. 한도 초기화

- 되돌리는 한도: 이번 주 저장(링크 · 이미지) · 오늘 다시 정리 5회 · 재분류 5회 · 챗봇 질문 30회 (PRD 4-1, CHAT-06)
- 생성 시각을 앞으로 옮기는 방식이다
  - 이번 주(월요일부터, 한국 시간) 만든 저장물은 7일 앞으로 옮긴다. 저장 카드의 저장 시각이 지난주로 보인다
  - 오늘(한국 시간) 만든 정리 작업 · 채팅 메시지는 하루 앞으로 옮긴다
- 외부 AI 비용 안전장치(토큰 상한)는 되돌리지 않는다
- 정리 중 · 재분류 중인 저장물이 있을 때 부르면 요청 시각도 하루 앞으로 가서 5분을 넘긴 것으로 본다. 정리 중이던 저장물은 다음 확인 때 정리 실패가 된다. 진행 중인 것이 없을 때 부른다
- 탈퇴한 뒤 같은 카카오 계정으로 다시 가입한 회원은 예전 회원이 쓴 만큼은 되돌아가지 않는다. 저장은 이번 주, 나머지는 오늘 쓴 것이다 (인증 · 계정 A-8)
- 다른 API처럼 액세스 토큰이 필요하다. 토큰의 회원 것만 되돌린다
- 응답 `data`: 옮긴 행 수

| 필드 | 설명 |
|---|---|
| `savedItems` | 저장물 |
| `processingJobs` | 정리 작업 |
| `chatMessages` | 채팅 메시지 |
