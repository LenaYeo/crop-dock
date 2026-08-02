# Crop-Dock 프로젝트

## 개요
농약 안전 정보 시스템 관련 서비스. 농약등록정보 OpenAPI를 활용한 프로젝트.

## 기술 스택
- **Web (FE)**: Next.js (TypeScript, React, Tailwind CSS, shadcn/ui)
- **API (BE)**: FastAPI (Python)
- **DB**: PostgreSQL

## 프로젝트 구조
```
crop-dock/
├── web/                    # [Next.js] 프론트엔드
├── api/                    # [FastAPI] 백엔드 & 농진청 연동 API
├── CLAUDE.md
├── .gitignore
└── docker-compose.yml      # DB 및 전체 서비스 로컬 실행용
```

## 개발 컨벤션

### Web - Next.js (web/)
- App Router 사용
- TypeScript strict mode
- 컴포넌트는 함수형 컴포넌트로 작성
- 스타일링: Tailwind CSS + shadcn/ui
- 컴포넌트 추가: `cd web && npx shadcn@latest add <component>`

### API - FastAPI (api/)
- Python 3.11+
- 비동기 엔드포인트 기본 사용 (`async def`)
- Pydantic v2 모델 사용
- API 라우터는 `api/app/routers/`에 배치

### 공통
- 커밋 메시지: 한글 사용 가능, 변경 사유 중심으로 작성
- 브랜치 전략: main → feature/xxx

## 주요 명령어
- Web 개발 서버: `cd web && npm run dev`
- API 개발 서버: `cd api && uvicorn app.main:app --reload`
- Web 테스트: `cd web && npm test`
- API 테스트: `cd api && pytest`
- 전체 서비스 실행: `docker-compose up`
