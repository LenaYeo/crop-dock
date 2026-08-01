# Crop-Dock 설계 문서

## 1. 개요

농약 판매 매장을 위한 AI 어시스턴트 웹 서비스. Win-Win Pro(기존 POS) 데이터와 농진청 농약등록정보 OpenAPI를 기반으로, LLM이 매장 관리자/직원의 질문에 답변하고 의사결정을 지원한다.

## 2. 용어 정의

| 용어 | 설명 |
|------|------|
| 매장 | 농약 판매 사업장 단위 (stores 테이블) |
| 매장 관리자 | 매장의 owner role 사용자 |
| 매장 직원 | 매장의 staff role 사용자 |
| 고객 | 매장에서 농약을 구매하는 사람 (customers 테이블) |

## 3. 기술 스택

| 레이어 | 기술 |
|--------|------|
| Frontend | Next.js (TypeScript, App Router, Tailwind CSS, shadcn/ui) |
| Backend | FastAPI (Python 3.11+, async) |
| Database | PostgreSQL + pgvector |
| LLM | Provider 교체 가능 구조 (로컬 LLM 테스트, Claude/OpenAI API 연동) |
| Observability | Langfuse (셀프호스팅, LLM 트레이싱/비용 추적/프롬프트 관리) |
| 외부 API | 농진청 농약등록정보 OpenAPI (https://psis.rda.go.kr/openApi/service.do) |

## 4. 아키텍처

```
┌──────────────┐
│  web (Next.js)│
└──────┬───────┘
       │ HTTP
       ▼
┌──────────────┐     ┌─────────────────┐
│  api (FastAPI)│────▶│  LLM Provider   │
│              │     │  (Local/Claude/  │
│  · 채팅 엔드포인트│     │   OpenAI)       │
│  · Tool 실행기 │     └─────────────────┘
│  · RAG 검색기  │            │
│  · 인증/세션   │            │ (트레이싱)
└──┬──┬────┬───┘            ▼
   │  │    │        ┌──────────────┐
   ▼  ▼    ▼        │  Langfuse    │
┌────┐┌────────┐┌──────────────────┐
│ DB ││Vector  ││농진청 API         │
│    ││Store   ││                  │
└────┘└────────┘└──────────────────┘
        ▲
        │ (임베딩)
  · 농약관리법/PLS 규정
  · 병해충 방제 가이드
  · 매장 메모/노하우
```

### Langfuse 추적 대상

| 항목 | 설명 |
|------|------|
| 대화별 트레이스 | 사용자 메시지 → Tool 호출 → LLM 응답 전체 흐름 |
| Tool 실행 시간 | 농진청 API, DB 쿼리, 벡터 검색 각각의 지연 시간 |
| 토큰 사용량/비용 | LLM 호출당 input/output 토큰 수 |
| 에러 로깅 | Tool 실패, LLM 타임아웃 등 |

### 데이터 흐름

1. 매장 직원/관리자가 브라우저에서 메시지 입력
2. web → api (POST /chat)
3. api가 LLM에 시스템 프롬프트 + 대화 히스토리 + Tool 목록 전달
4. LLM이 필요 시 Tool 호출 요청
5. api가 Tool 실행 (DB 쿼리 / 농진청 API / 벡터 검색)
6. 실행 결과를 LLM에 반환
7. LLM이 자연어 응답 생성
8. web에 스트리밍 표시

## 5. 데이터 모델

### Crop-Dock 고유 테이블

#### users (로그인 사용자)

| 컬럼 | 타입 | 제약 | 설명 |
|------|------|------|------|
| id | BIGINT | PK, AUTO_INCREMENT | |
| store_id | BIGINT | FK (stores) | 소속 매장 |
| username | VARCHAR(50) | UNIQUE, NOT NULL | 로그인 아이디 |
| password_hash | VARCHAR(255) | NOT NULL | bcrypt 해시 |
| name | VARCHAR(50) | NOT NULL | 표시 이름 |
| role | VARCHAR(10) | NOT NULL | owner / staff |
| created_at | TIMESTAMP | NOT NULL | |

#### stores (매장)

| 컬럼 | 타입 | 제약 | 설명 |
|------|------|------|------|
| id | BIGINT | PK, AUTO_INCREMENT | |
| store_code | VARCHAR(20) | UNIQUE, NOT NULL | 매장 코드 |
| store_name | VARCHAR(100) | NOT NULL | 매장명 |
| biz_no | VARCHAR(20) | | 사업자등록번호 |
| owner_name | VARCHAR(50) | | 대표자명 |
| phone | VARCHAR(20) | | 매장 전화번호 |
| address | VARCHAR(200) | | 매장 주소 |
| created_at | TIMESTAMP | NOT NULL | |

#### conversations (대화 세션)

| 컬럼 | 타입 | 제약 | 설명 |
|------|------|------|------|
| id | BIGINT | PK, AUTO_INCREMENT | |
| user_id | BIGINT | FK (users) | |
| title | VARCHAR(100) | | 대화 제목 (첫 메시지 기반 자동 생성) |
| created_at | TIMESTAMP | NOT NULL | |
| updated_at | TIMESTAMP | NOT NULL | |

#### messages (채팅 메시지)

| 컬럼 | 타입 | 제약 | 설명 |
|------|------|------|------|
| id | BIGINT | PK, AUTO_INCREMENT | |
| conversation_id | BIGINT | FK (conversations) | |
| role | VARCHAR(10) | NOT NULL | user / assistant / tool |
| content | TEXT | | 메시지 본문 |
| tool_calls | JSONB | | LLM의 Tool 호출 요청 |
| tool_call_id | VARCHAR(50) | | Tool 응답 시 호출 ID |
| created_at | TIMESTAMP | NOT NULL | |

#### documents (RAG 원본 문서)

| 컬럼 | 타입 | 제약 | 설명 |
|------|------|------|------|
| id | BIGINT | PK, AUTO_INCREMENT | |
| title | VARCHAR(200) | NOT NULL | 문서 제목 |
| source | VARCHAR(500) | | 출처 URL 또는 파일 경로 |
| doc_type | VARCHAR(20) | NOT NULL | regulation / guide / memo |
| created_at | TIMESTAMP | NOT NULL | |

#### document_chunks (RAG 청크 + 벡터)

| 컬럼 | 타입 | 제약 | 설명 |
|------|------|------|------|
| id | BIGINT | PK, AUTO_INCREMENT | |
| document_id | BIGINT | FK (documents) | |
| content | TEXT | NOT NULL | 청크 텍스트 |
| embedding | vector(1536) | | pgvector 임베딩 |
| chunk_index | INT | NOT NULL | 문서 내 순서 |

### Win-Win Pro 임포트 테이블

Win-Win Pro 스키마를 그대로 유지하되, 각 테이블에 `synced_at TIMESTAMP` 컬럼을 추가하여 동기화 시점을 추적한다.

- `customers` — 고객 정보, 외상 현황
- `products` — 품목/재고 정보, PLS 등록번호
- `sales_orders` — 매출 헤더
- `sales_order_details` — 매출 상세 + 농진청 전송 상태
- `store_info` — 사업장 정보

## 6. LLM Tool 설계

| Tool명 | 입력 파라미터 | 데이터 소스 | 용도 |
|--------|-------------|-----------|------|
| `search_pesticide` | cropName, diseaseWeedName, pestiKorName, compName (모두 선택) | 농진청 API (SVC01) | 조건에 맞는 농약 목록 조회 |
| `get_pesticide_detail` | pestiCode, diseaseUseSeq | 농진청 API (SVC02) | 농약 상세정보 (독성, 희석배수, 안전사용기준) |
| `search_customer` | name 또는 mobile | Crop-Dock DB | 고객 검색 |
| `get_customer_sales` | customer_code, start_date(선택), end_date(선택) | Crop-Dock DB | 고객별 구매 이력 + 외상 현황 |
| `get_sales_summary` | start_date, end_date, group_by(day/month) | Crop-Dock DB | 기간별 매출 요약 |
| `get_inventory` | product_name(선택), category(선택) | Crop-Dock DB | 재고 현황, 부족 품목 경고 |
| `search_knowledge` | query(자연어) | pgvector | 규정/가이드/매장 메모 RAG 검색 |

## 7. 시스템 프롬프트

```
당신은 농약 판매 매장의 AI 어시스턴트입니다.
매장명: {store_name}
현재 사용자: {user_name} ({role})

역할:
- 고객에게 적합한 농약을 추천할 때는 반드시 농진청 등록 정보를 기반으로 합니다
- 안전사용기준(수확 전 일수, 사용 횟수)을 항상 함께 안내합니다
- 매장 재고에 있는 제품을 우선 추천합니다
- 고객 구매 이력을 참고해서 맥락 있는 답변을 합니다
```

## 8. 프론트엔드 UI

### 레이아웃

```
┌─────────────────────────────────────────────┐
│  상단바: 매장명 | 사용자명 | 로그아웃        │
├────────────┬────────────────────────────────┤
│  사이드바   │       메인 영역                │
│            │                                │
│  [네비게이션]│   현재: 채팅 화면              │
│  · AI 채팅  │   향후: 대시보드, 고객관리 등   │
│  (향후 확장) │                                │
│  · 대시보드  │                                │
│  · 고객 관리 │                                │
│  · 재고 관리 │                                │
│  · 매출장   │                                │
│  · 설정    │                                │
└────────────┴────────────────────────────────┘
```

### Next.js 라우트 구조

```
web/src/app/
├── layout.tsx              ← 상단바 + 사이드바 (공통)
├── login/page.tsx          ← 로그인
├── chat/
│   ├── layout.tsx          ← 대화 목록 사이드 패널
│   └── [conversationId]/
│       └── page.tsx        ← 채팅 화면
├── dashboard/page.tsx      ← (향후)
├── customers/page.tsx      ← (향후)
├── inventory/page.tsx      ← (향후)
└── settings/page.tsx       ← (향후)
```

### 채팅 UI 요소

- 일반 텍스트: 마크다운 렌더링
- Tool 결과: 구조화된 카드/표로 표시 (농약 검색 결과 → 표, 고객 정보 → 프로필 카드)
- 스트리밍 응답 지원

## 9. 인증

| 항목 | 설계 |
|------|------|
| 방식 | JWT (access token + refresh token) |
| 로그인 | 매장 코드 + 아이디 + 비밀번호 |
| 권한 | owner: 모든 기능 + 사용자 관리, staff: 채팅 + 조회 |
| 세션 | access token 30분, refresh token 7일 |

## 10. 에러 처리

| 상황 | 처리 |
|------|------|
| 농진청 API 응답 없음 / 타임아웃 | LLM에 "현재 농진청 시스템에 접속할 수 없습니다" 전달 |
| 농진청 API 에러코드 (ERR_101~901) | 에러 메시지를 LLM에 전달, AI가 해석해서 안내 |
| LLM 응답 실패 | 고정 에러 메시지 표시 |
| DB 쿼리 실패 | 에러 로깅 후 LLM에 전달 |
| 농진청 API 10 TPS 제한 | api 서버에서 rate limiter로 요청 큐잉 |

## 11. 테스트 전략

| 레이어 | 방법 | 도구 |
|--------|------|------|
| api - Tool 함수 | 단위 테스트. 농진청 API는 mock | pytest |
| api - 채팅 엔드포인트 | 통합 테스트. LLM mock | pytest + httpx |
| web - UI 컴포넌트 | 컴포넌트 테스트 | Vitest + React Testing Library |
| E2E | 로그인 → 채팅 → 응답 확인 | Playwright |

## 12. 개발 단계 (Phase)

### Phase 1 — 기반 구축
- api: FastAPI 프로젝트 세팅 + DB 스키마(마이그레이션) + JWT 인증
- web: 로그인 화면 + 공통 레이아웃 (상단바 + 네비게이션 사이드바)

### Phase 2 — AI 채팅 코어
- api: LLM provider 추상화 + 채팅 엔드포인트 (스트리밍)
- api: 농진청 API Tool (search_pesticide, get_pesticide_detail)
- api: Langfuse 연동 (트레이싱, 토큰/비용 추적)
- docker-compose: Langfuse 컨테이너 추가
- web: 채팅 UI (대화 목록, 메시지 표시, 스트리밍, 입력)

### Phase 3 — 데이터 연동
- Win-Win Pro DB 임포트 스크립트
- DB Tool (search_customer, get_customer_sales, get_sales_summary, get_inventory)
- Tool 결과 카드 UI

### Phase 4 — RAG + 고도화
- pgvector 세팅 + 문서 임베딩 파이프라인
- search_knowledge Tool
- 매장 메모 입력/관리 기능

## 13. 농진청 OpenAPI 참고

- 서비스 URL: `https://psis.rda.go.kr/openApi/service.do`
- 인증: apiKey (농약안전정보시스템에서 발급)
- 응답 형식: XML
- 제한: 10 TPS, 최대 메시지 5000 byte

### 목록 조회 (SVC01)
- 필수: apiKey, serviceCode(SVC01), serviceType, displayCount, startPoint
- 선택: cropName, diseaseWeedName, pestiKorName, pestiBrandName, compName, useName 등

### 상세 조회 (SVC02)
- 필수: apiKey, serviceCode(SVC02), pestiCode, diseaseUseSeq
