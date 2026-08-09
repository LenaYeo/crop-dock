# Crop-Dock

농약판매점을 위한 AI 기반 업무 지원 시스템.
농진청(RDA) 농약등록정보 OpenAPI와 RAG를 결합하여, 농약 안전사용 정보를 자연어로 조회할 수 있다.

## 주요 기능

- **AI 채팅** — 농약 검색, 고객 조회, 매출 요약 등을 대화형으로 처리 (SSE 스트리밍)
- **농약 정보 검색** — 작물명·병해충·상품명으로 등록 농약 조회, 독성·희석배수·안전사용기준 확인
- **매장 지식베이스 (RAG)** — 규정·가이드·메모를 벡터 임베딩하여 유사도 검색
- **고객·매출 관리** — 고객 검색, 구매 이력, 외상 잔액, 일별/월별 매출 요약
- **메모 관리** — 매장별 메모 CRUD

## 기술 스택

| 영역 | 기술 |
|------|------|
| Frontend | Next.js, TypeScript, Tailwind CSS, shadcn/ui |
| Backend | FastAPI, Python 3.11+, async/await |
| Database | PostgreSQL 16 + pgvector |
| LLM | Ollama (로컬, 변경 가능) |
| LLM Tracing | Langfuse |
| 외부 API | 농진청 농약등록정보 OpenAPI |

## 프로젝트 구조

```
crop-dock/
├── web/          # Next.js 프론트엔드
├── api/          # FastAPI 백엔드
├── db/           # DB 초기화 스크립트 (pgvector, langfuse)
└── docker-compose.yml
```

## 로컬 실행

### 사전 준비

- Docker & Docker Compose
- Node.js 18+
- Python 3.11+
- Ollama (또는 OpenAI 호환 LLM 엔드포인트)

### 1. 환경변수 설정

```bash
cp api/.env.example api/.env
# api/.env 에서 RDA_API_KEY 등 필요한 값 입력
```

`web/.env.local`:
```
NEXT_PUBLIC_API_URL=http://localhost:8000
```

### 2. DB + Langfuse 실행

```bash
docker-compose up -d db langfuse
```

### 3. API 서버

```bash
cd api
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --reload
```

### 4. Web 개발 서버

```bash
cd web
npm install
npm run dev
```

### 전체 서비스 한 번에

```bash
docker-compose up
```

## 환경변수

| 변수 | 설명 | 기본값 |
|------|------|--------|
| `DATABASE_URL` | PostgreSQL 연결 문자열 | - |
| `JWT_SECRET` | JWT 서명 키 | - |
| `LLM_BASE_URL` | LLM 엔드포인트 | `http://localhost:11434/v1` |
| `LLM_MODEL` | 사용할 모델 | `llama3.2` |
| `RDA_API_KEY` | 농진청 OpenAPI 인증키 | - |
| `LANGFUSE_PUBLIC_KEY` | Langfuse 공개키 | - |
| `LANGFUSE_SECRET_KEY` | Langfuse 비밀키 | - |

## API 문서

API 서버 실행 후 http://localhost:8000/docs 에서 Swagger UI 확인.
