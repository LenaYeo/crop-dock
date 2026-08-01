# Phase 1: 기반 구축 구현 계획

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** FastAPI 백엔드(인증 포함)와 Next.js 프론트엔드(로그인 + 공통 레이아웃)를 세팅하여, 로그인하면 사이드바가 있는 메인 화면에 진입하는 동작하는 앱을 만든다.

**Architecture:** FastAPI가 PostgreSQL에 연결하여 stores/users 테이블을 관리하고 JWT 인증 엔드포인트를 제공한다. Next.js 프론트엔드가 로그인 폼에서 JWT를 받아 쿠키에 저장하고, 인증된 사용자만 메인 레이아웃(상단바 + 사이드바)에 접근할 수 있다. docker-compose로 PostgreSQL과 api를 함께 띄운다.

**Tech Stack:** FastAPI, SQLAlchemy 2.0 (async), Alembic, python-jose, passlib[bcrypt], PostgreSQL 16, Next.js 16, shadcn/ui, Tailwind CSS v4

## Global Constraints

- Python 3.11+, async def 기본
- Pydantic v2 모델 사용
- TypeScript strict mode
- Next.js App Router 사용 (pages router 사용 금지)
- 패키지 매니저: pip (api), npm (web)
- DB: PostgreSQL 16
- 환경변수는 .env 파일로 관리 (git에 커밋하지 않음)
- 한글 커밋 메시지 가능, 변경 사유 중심

---

### Task 1: FastAPI 프로젝트 스캐폴딩 + docker-compose

**Files:**
- Create: `api/app/__init__.py`
- Create: `api/app/main.py`
- Create: `api/app/config.py`
- Create: `api/requirements.txt`
- Create: `api/Dockerfile`
- Create: `docker-compose.yml`
- Create: `api/.env.example`

**Interfaces:**
- Consumes: 없음 (최초 태스크)
- Produces: `GET /health` → `{"status": "ok"}`, FastAPI 앱 인스턴스 `app`

- [ ] **Step 1: api/requirements.txt 작성**

```
fastapi==0.115.*
uvicorn[standard]==0.34.*
sqlalchemy[asyncio]==2.0.*
asyncpg==0.30.*
alembic==1.15.*
python-jose[cryptography]==3.3.*
passlib[bcrypt]==1.7.*
pydantic==2.*
pydantic-settings==2.*
httpx==0.28.*
pytest==8.*
pytest-asyncio==0.25.*
```

- [ ] **Step 2: api/app/config.py 작성**

```python
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    database_url: str = "postgresql+asyncpg://crop:crop@localhost:5432/cropdb"
    jwt_secret: str = "change-me-in-production"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 30
    refresh_token_expire_days: int = 7

    model_config = {"env_file": ".env"}


settings = Settings()
```

- [ ] **Step 3: api/app/main.py 작성**

```python
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(title="Crop-Dock API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
async def health():
    return {"status": "ok"}
```

- [ ] **Step 4: api/app/__init__.py 빈 파일 생성**

빈 파일로 생성한다.

- [ ] **Step 5: api/.env.example 작성**

```
DATABASE_URL=postgresql+asyncpg://crop:crop@localhost:5432/cropdb
JWT_SECRET=change-me-in-production
```

- [ ] **Step 6: api/Dockerfile 작성**

```dockerfile
FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--reload"]
```

- [ ] **Step 7: docker-compose.yml 작성 (루트)**

```yaml
services:
  db:
    image: postgres:16
    environment:
      POSTGRES_USER: crop
      POSTGRES_PASSWORD: crop
      POSTGRES_DB: cropdb
    ports:
      - "5432:5432"
    volumes:
      - pgdata:/var/lib/postgresql/data

  api:
    build: ./api
    ports:
      - "8000:8000"
    environment:
      DATABASE_URL: postgresql+asyncpg://crop:crop@db:5432/cropdb
      JWT_SECRET: dev-secret-key
    depends_on:
      - db
    volumes:
      - ./api:/app

volumes:
  pgdata:
```

- [ ] **Step 8: docker-compose로 실행 확인**

Run: `docker-compose up --build -d && sleep 5 && curl http://localhost:8000/health`
Expected: `{"status":"ok"}`

- [ ] **Step 9: 커밋**

```bash
git add api/ docker-compose.yml
git commit -m "feat: FastAPI 프로젝트 스캐폴딩 + docker-compose 구성"
```

---

### Task 2: DB 모델 + Alembic 마이그레이션 (stores, users)

**Files:**
- Create: `api/app/database.py`
- Create: `api/app/models/__init__.py`
- Create: `api/app/models/store.py`
- Create: `api/app/models/user.py`
- Create: `api/alembic.ini`
- Create: `api/alembic/env.py`
- Create: `api/alembic/script.py.mako`
- Create: `api/alembic/versions/` (디렉토리)

**Interfaces:**
- Consumes: `api/app/config.py` → `settings.database_url`
- Produces:
  - `get_db() -> AsyncGenerator[AsyncSession]` (FastAPI Depends용)
  - `Store` SQLAlchemy 모델 (id, store_code, store_name, biz_no, owner_name, phone, address, created_at)
  - `User` SQLAlchemy 모델 (id, store_id FK, username, password_hash, name, role, created_at)

- [ ] **Step 1: api/app/database.py 작성**

```python
from collections.abc import AsyncGenerator

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

from app.config import settings

engine = create_async_engine(settings.database_url)
async_session = async_sessionmaker(engine, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


async def get_db() -> AsyncGenerator[AsyncSession]:
    async with async_session() as session:
        yield session
```

- [ ] **Step 2: api/app/models/__init__.py 작성**

```python
from app.models.store import Store
from app.models.user import User

__all__ = ["Store", "User"]
```

- [ ] **Step 3: api/app/models/store.py 작성**

```python
from datetime import datetime

from sqlalchemy import String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class Store(Base):
    __tablename__ = "stores"

    id: Mapped[int] = mapped_column(primary_key=True)
    store_code: Mapped[str] = mapped_column(String(20), unique=True, nullable=False)
    store_name: Mapped[str] = mapped_column(String(100), nullable=False)
    biz_no: Mapped[str | None] = mapped_column(String(20))
    owner_name: Mapped[str | None] = mapped_column(String(50))
    phone: Mapped[str | None] = mapped_column(String(20))
    address: Mapped[str | None] = mapped_column(String(200))
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())

    users: Mapped[list["User"]] = relationship(back_populates="store")  # noqa: F821
```

- [ ] **Step 4: api/app/models/user.py 작성**

```python
from datetime import datetime

from sqlalchemy import ForeignKey, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    store_id: Mapped[int] = mapped_column(ForeignKey("stores.id"), nullable=False)
    username: Mapped[str] = mapped_column(String(50), unique=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    name: Mapped[str] = mapped_column(String(50), nullable=False)
    role: Mapped[str] = mapped_column(String(10), nullable=False)  # owner | staff
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())

    store: Mapped["Store"] = relationship(back_populates="users")  # noqa: F821
```

- [ ] **Step 5: Alembic 초기화**

Run: `cd api && pip install -r requirements.txt && alembic init alembic`

- [ ] **Step 6: alembic/env.py 수정 — target_metadata 연결**

`alembic/env.py`의 `target_metadata`를 수정:

```python
# 기존: target_metadata = None
# 변경:
from app.database import Base
from app.models import Store, User  # noqa: F401

target_metadata = Base.metadata
```

`run_migrations_online()` 함수에서 connectable을 설정:

```python
from app.config import settings

config.set_main_option("sqlalchemy.url", settings.database_url.replace("+asyncpg", ""))
```

- [ ] **Step 7: 마이그레이션 생성 및 적용**

Run: `cd api && alembic revision --autogenerate -m "create stores and users tables" && alembic upgrade head`

- [ ] **Step 8: DB에 테이블 생성 확인**

Run: `docker-compose exec db psql -U crop -d cropdb -c "\dt"`
Expected: `stores`와 `users` 테이블이 존재

- [ ] **Step 9: 커밋**

```bash
git add api/app/database.py api/app/models/ api/alembic.ini api/alembic/
git commit -m "feat: stores, users 테이블 모델 및 Alembic 마이그레이션"
```

---

### Task 3: JWT 인증 엔드포인트 (로그인, 토큰 갱신, 시드 데이터)

**Files:**
- Create: `api/app/routers/__init__.py`
- Create: `api/app/routers/auth.py`
- Create: `api/app/schemas/__init__.py`
- Create: `api/app/schemas/auth.py`
- Create: `api/app/services/__init__.py`
- Create: `api/app/services/auth.py`
- Create: `api/app/seed.py`
- Create: `api/tests/__init__.py`
- Create: `api/tests/test_auth.py`
- Modify: `api/app/main.py` — auth 라우터 등록

**Interfaces:**
- Consumes: `User` 모델, `get_db()`, `settings`
- Produces:
  - `POST /auth/login` (body: `{"store_code": str, "username": str, "password": str}`) → `{"access_token": str, "refresh_token": str, "user": {...}}`
  - `POST /auth/refresh` (body: `{"refresh_token": str}`) → `{"access_token": str}`
  - `GET /auth/me` (Header: `Authorization: Bearer <token>`) → `{"id": int, "username": str, "name": str, "role": str, "store": {...}}`
  - `get_current_user(token) -> User` (FastAPI Depends용)

- [ ] **Step 1: api/app/schemas/auth.py 작성**

```python
from pydantic import BaseModel


class LoginRequest(BaseModel):
    store_code: str
    username: str
    password: str


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    user: "UserResponse"


class RefreshRequest(BaseModel):
    refresh_token: str


class AccessTokenResponse(BaseModel):
    access_token: str


class StoreResponse(BaseModel):
    id: int
    store_code: str
    store_name: str

    model_config = {"from_attributes": True}


class UserResponse(BaseModel):
    id: int
    username: str
    name: str
    role: str
    store: StoreResponse

    model_config = {"from_attributes": True}
```

- [ ] **Step 2: api/app/schemas/__init__.py 빈 파일 생성**

- [ ] **Step 3: api/app/services/auth.py 작성**

```python
from datetime import datetime, timedelta, timezone

from jose import JWTError, jwt
from passlib.context import CryptContext
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.config import settings
from app.models.store import Store
from app.models.user import User

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def hash_password(password: str) -> str:
    return pwd_context.hash(password)


def verify_password(plain: str, hashed: str) -> bool:
    return pwd_context.verify(plain, hashed)


def create_token(user_id: int, token_type: str) -> str:
    if token_type == "access":
        expire = datetime.now(timezone.utc) + timedelta(minutes=settings.access_token_expire_minutes)
    else:
        expire = datetime.now(timezone.utc) + timedelta(days=settings.refresh_token_expire_days)
    payload = {"sub": str(user_id), "type": token_type, "exp": expire}
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def decode_token(token: str) -> dict:
    try:
        return jwt.decode(token, settings.jwt_secret, algorithms=[settings.jwt_algorithm])
    except JWTError:
        return {}


async def authenticate_user(db: AsyncSession, store_code: str, username: str, password: str) -> User | None:
    stmt = (
        select(User)
        .join(Store)
        .where(Store.store_code == store_code, User.username == username)
        .options(selectinload(User.store))
    )
    result = await db.execute(stmt)
    user = result.scalar_one_or_none()
    if user is None or not verify_password(password, user.password_hash):
        return None
    return user


async def get_user_by_id(db: AsyncSession, user_id: int) -> User | None:
    stmt = select(User).where(User.id == user_id).options(selectinload(User.store))
    result = await db.execute(stmt)
    return result.scalar_one_or_none()
```

- [ ] **Step 4: api/app/services/__init__.py 빈 파일 생성**

- [ ] **Step 5: api/app/routers/auth.py 작성**

```python
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.schemas.auth import (
    AccessTokenResponse,
    LoginRequest,
    RefreshRequest,
    TokenResponse,
    UserResponse,
)
from app.services.auth import (
    authenticate_user,
    create_token,
    decode_token,
    get_user_by_id,
)

router = APIRouter(prefix="/auth", tags=["auth"])
security = HTTPBearer()


@router.post("/login", response_model=TokenResponse)
async def login(body: LoginRequest, db: AsyncSession = Depends(get_db)):
    user = await authenticate_user(db, body.store_code, body.username, body.password)
    if user is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="인증 실패")
    access_token = create_token(user.id, "access")
    refresh_token = create_token(user.id, "refresh")
    return TokenResponse(access_token=access_token, refresh_token=refresh_token, user=UserResponse.model_validate(user))


@router.post("/refresh", response_model=AccessTokenResponse)
async def refresh(body: RefreshRequest, db: AsyncSession = Depends(get_db)):
    payload = decode_token(body.refresh_token)
    if payload.get("type") != "refresh":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="유효하지 않은 토큰")
    user = await get_user_by_id(db, int(payload["sub"]))
    if user is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="사용자 없음")
    access_token = create_token(user.id, "access")
    return AccessTokenResponse(access_token=access_token)


async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: AsyncSession = Depends(get_db),
):
    payload = decode_token(credentials.credentials)
    if payload.get("type") != "access":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="유효하지 않은 토큰")
    user = await get_user_by_id(db, int(payload["sub"]))
    if user is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="사용자 없음")
    return user


@router.get("/me", response_model=UserResponse)
async def me(current_user=Depends(get_current_user)):
    return UserResponse.model_validate(current_user)
```

- [ ] **Step 6: api/app/routers/__init__.py 빈 파일 생성**

- [ ] **Step 7: api/app/main.py에 라우터 등록**

기존 main.py에 추가:

```python
from app.routers.auth import router as auth_router

app.include_router(auth_router)
```

- [ ] **Step 8: api/app/seed.py 작성 (테스트용 시드 데이터)**

```python
import asyncio

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import async_session, engine, Base
from app.models.store import Store
from app.models.user import User
from app.services.auth import hash_password


async def seed():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with async_session() as db:
        db: AsyncSession
        result = await db.execute(select(Store).where(Store.store_code == "STORE001"))
        if result.scalar_one_or_none() is not None:
            print("시드 데이터가 이미 존재합니다.")
            return

        store = Store(store_code="STORE001", store_name="테스트 농약사", owner_name="홍길동", phone="063-123-4567", address="전북 전주시 덕진구")
        db.add(store)
        await db.flush()

        admin = User(store_id=store.id, username="admin", password_hash=hash_password("admin123"), name="관리자", role="owner")
        staff = User(store_id=store.id, username="staff1", password_hash=hash_password("staff123"), name="직원1", role="staff")
        db.add_all([admin, staff])
        await db.commit()
        print("시드 데이터 생성 완료: STORE001 / admin:admin123 / staff1:staff123")


if __name__ == "__main__":
    asyncio.run(seed())
```

- [ ] **Step 9: 테스트 작성 — api/tests/test_auth.py**

```python
import pytest
from httpx import ASGITransport, AsyncClient

from app.main import app


@pytest.fixture
async def client():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        yield c


@pytest.mark.asyncio
async def test_login_success(client):
    resp = await client.post("/auth/login", json={"store_code": "STORE001", "username": "admin", "password": "admin123"})
    assert resp.status_code == 200
    data = resp.json()
    assert "access_token" in data
    assert "refresh_token" in data
    assert data["user"]["username"] == "admin"
    assert data["user"]["role"] == "owner"
    assert data["user"]["store"]["store_code"] == "STORE001"


@pytest.mark.asyncio
async def test_login_wrong_password(client):
    resp = await client.post("/auth/login", json={"store_code": "STORE001", "username": "admin", "password": "wrong"})
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_me_with_valid_token(client):
    login_resp = await client.post("/auth/login", json={"store_code": "STORE001", "username": "admin", "password": "admin123"})
    token = login_resp.json()["access_token"]
    resp = await client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 200
    assert resp.json()["username"] == "admin"


@pytest.mark.asyncio
async def test_refresh_token(client):
    login_resp = await client.post("/auth/login", json={"store_code": "STORE001", "username": "admin", "password": "admin123"})
    refresh_token = login_resp.json()["refresh_token"]
    resp = await client.post("/auth/refresh", json={"refresh_token": refresh_token})
    assert resp.status_code == 200
    assert "access_token" in resp.json()


@pytest.mark.asyncio
async def test_me_without_token(client):
    resp = await client.get("/auth/me")
    assert resp.status_code == 403
```

- [ ] **Step 10: api/tests/__init__.py 빈 파일 생성**

- [ ] **Step 11: 시드 데이터 생성 후 테스트 실행**

Run: `cd api && python -m app.seed && pytest tests/test_auth.py -v`
Expected: 5개 테스트 모두 PASS

- [ ] **Step 12: 커밋**

```bash
git add api/app/routers/ api/app/schemas/ api/app/services/ api/app/seed.py api/tests/
git commit -m "feat: JWT 인증 엔드포인트 (로그인, 토큰 갱신, /me)"
```

---

### Task 4: Next.js 로그인 페이지

**Files:**
- Create: `web/src/lib/api.ts`
- Create: `web/src/lib/auth.ts`
- Create: `web/src/app/login/page.tsx`
- Create: `web/src/components/login-form.tsx`
- Modify: `web/src/app/layout.tsx` — lang="ko" 변경, metadata 수정
- Modify: `web/src/app/page.tsx` — 로그인 페이지로 리다이렉트

**Interfaces:**
- Consumes: `POST /auth/login`, `POST /auth/refresh`, `GET /auth/me` (api 엔드포인트)
- Produces:
  - `apiClient.post("/auth/login", body)` → TokenResponse
  - `getToken()` / `setTokens()` / `clearTokens()` — 로컬스토리지 기반 토큰 관리
  - `/login` 페이지 — 매장 코드 + 아이디 + 비밀번호 입력 폼

- [ ] **Step 1: shadcn/ui 컴포넌트 추가**

Run: `cd web && npx shadcn@latest add input label card`

- [ ] **Step 2: web/src/lib/api.ts 작성**

```typescript
const API_BASE = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

interface FetchOptions extends RequestInit {
  json?: unknown;
}

export async function apiFetch<T>(path: string, options: FetchOptions = {}): Promise<T> {
  const { json, headers: customHeaders, ...rest } = options;

  const headers: Record<string, string> = {
    ...(customHeaders as Record<string, string>),
  };

  if (json !== undefined) {
    headers["Content-Type"] = "application/json";
  }

  const token = typeof window !== "undefined" ? localStorage.getItem("access_token") : null;
  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }

  const res = await fetch(`${API_BASE}${path}`, {
    ...rest,
    headers,
    body: json !== undefined ? JSON.stringify(json) : rest.body,
  });

  if (!res.ok) {
    const errorBody = await res.json().catch(() => ({}));
    throw new ApiError(res.status, errorBody.detail ?? "요청 실패");
  }

  return res.json() as Promise<T>;
}

export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
  ) {
    super(message);
  }
}
```

- [ ] **Step 3: web/src/lib/auth.ts 작성**

```typescript
import { apiFetch } from "./api";

interface StoreInfo {
  id: number;
  store_code: string;
  store_name: string;
}

export interface AuthUser {
  id: number;
  username: string;
  name: string;
  role: string;
  store: StoreInfo;
}

interface TokenResponse {
  access_token: string;
  refresh_token: string;
  user: AuthUser;
}

export function getAccessToken(): string | null {
  return typeof window !== "undefined" ? localStorage.getItem("access_token") : null;
}

export function setTokens(access: string, refresh: string): void {
  localStorage.setItem("access_token", access);
  localStorage.setItem("refresh_token", refresh);
}

export function clearTokens(): void {
  localStorage.removeItem("access_token");
  localStorage.removeItem("refresh_token");
}

export async function login(storeCode: string, username: string, password: string): Promise<AuthUser> {
  const data = await apiFetch<TokenResponse>("/auth/login", {
    method: "POST",
    json: { store_code: storeCode, username, password },
  });
  setTokens(data.access_token, data.refresh_token);
  return data.user;
}

export async function fetchMe(): Promise<AuthUser> {
  return apiFetch<AuthUser>("/auth/me");
}

export function logout(): void {
  clearTokens();
  window.location.href = "/login";
}
```

- [ ] **Step 4: web/src/components/login-form.tsx 작성**

```tsx
"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { login } from "@/lib/auth";
import { ApiError } from "@/lib/api";

export function LoginForm() {
  const router = useRouter();
  const [storeCode, setStoreCode] = useState("");
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError("");
    setLoading(true);

    try {
      await login(storeCode, username, password);
      router.push("/chat");
    } catch (err) {
      if (err instanceof ApiError) {
        setError(err.message);
      } else {
        setError("로그인에 실패했습니다.");
      }
    } finally {
      setLoading(false);
    }
  }

  return (
    <form onSubmit={handleSubmit} className="space-y-4">
      <div className="space-y-2">
        <Label htmlFor="storeCode">매장 코드</Label>
        <Input id="storeCode" value={storeCode} onChange={(e) => setStoreCode(e.target.value)} placeholder="STORE001" required />
      </div>
      <div className="space-y-2">
        <Label htmlFor="username">아이디</Label>
        <Input id="username" value={username} onChange={(e) => setUsername(e.target.value)} placeholder="admin" required />
      </div>
      <div className="space-y-2">
        <Label htmlFor="password">비밀번호</Label>
        <Input id="password" type="password" value={password} onChange={(e) => setPassword(e.target.value)} required />
      </div>
      {error && <p className="text-sm text-destructive">{error}</p>}
      <Button type="submit" className="w-full" disabled={loading}>
        {loading ? "로그인 중..." : "로그인"}
      </Button>
    </form>
  );
}
```

- [ ] **Step 5: web/src/app/login/page.tsx 작성**

```tsx
import { Card } from "@/components/ui/card";
import { LoginForm } from "@/components/login-form";

export default function LoginPage() {
  return (
    <div className="flex min-h-screen items-center justify-center bg-muted/40">
      <Card className="w-full max-w-sm p-6">
        <h1 className="mb-6 text-center text-2xl font-bold">Crop-Dock</h1>
        <LoginForm />
      </Card>
    </div>
  );
}
```

- [ ] **Step 6: web/src/app/layout.tsx 수정**

lang="en"을 lang="ko"로, metadata의 title/description 수정:

```tsx
export const metadata: Metadata = {
  title: "Crop-Dock",
  description: "농약 매장 AI 어시스턴트",
};
```

```tsx
<html lang="ko" ...>
```

- [ ] **Step 7: web/src/app/page.tsx — 로그인으로 리다이렉트**

```tsx
import { redirect } from "next/navigation";

export default function Home() {
  redirect("/login");
}
```

- [ ] **Step 8: .env.local 생성**

`web/.env.local` 파일 생성 (.gitignore에 이미 포함됨):

```
NEXT_PUBLIC_API_URL=http://localhost:8000
```

- [ ] **Step 9: 브라우저에서 로그인 테스트**

Run: `cd web && npm run dev`
브라우저에서 `http://localhost:3000` 접속 → 로그인 페이지 표시 확인
매장코드: STORE001, 아이디: admin, 비밀번호: admin123 입력 → /chat으로 이동 (아직 404)

- [ ] **Step 10: 커밋**

```bash
git add web/src/lib/ web/src/components/login-form.tsx web/src/app/login/ web/src/app/page.tsx web/src/app/layout.tsx
git commit -m "feat: 로그인 페이지 및 JWT 인증 클라이언트"
```

---

### Task 5: 공통 레이아웃 (상단바 + 사이드바) + 채팅 플레이스홀더

**Files:**
- Create: `web/src/components/sidebar.tsx`
- Create: `web/src/components/topbar.tsx`
- Create: `web/src/app/(app)/layout.tsx`
- Create: `web/src/app/(app)/chat/page.tsx`
- Modify: `web/src/app/layout.tsx` — 가능하면 변경 없음

**Interfaces:**
- Consumes: `fetchMe()`, `logout()`, `getAccessToken()` from `@/lib/auth`
- Produces:
  - `(app)` 라우트 그룹: 인증된 사용자만 접근 가능한 레이아웃
  - `Sidebar` 컴포넌트: 네비게이션 메뉴 (AI 채팅 활성화, 나머지 비활성)
  - `Topbar` 컴포넌트: 매장명, 사용자명, 로그아웃 버튼
  - `/chat` 페이지: "AI 채팅 준비 중" 플레이스홀더

- [ ] **Step 1: shadcn/ui 컴포넌트 추가**

Run: `cd web && npx shadcn@latest add avatar separator tooltip`

- [ ] **Step 2: web/src/components/topbar.tsx 작성**

```tsx
"use client";

import { Button } from "@/components/ui/button";
import { type AuthUser, logout } from "@/lib/auth";
import { LogOut } from "lucide-react";

export function Topbar({ user }: { user: AuthUser }) {
  return (
    <header className="flex h-14 items-center justify-between border-b px-4">
      <span className="font-semibold">{user.store.store_name}</span>
      <div className="flex items-center gap-3">
        <span className="text-sm text-muted-foreground">{user.name}</span>
        <Button variant="ghost" size="icon-sm" onClick={logout}>
          <LogOut className="size-4" />
        </Button>
      </div>
    </header>
  );
}
```

- [ ] **Step 3: web/src/components/sidebar.tsx 작성**

```tsx
"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { MessageSquare, LayoutDashboard, Users, Package, Receipt, Settings } from "lucide-react";
import { cn } from "@/lib/utils";
import { Separator } from "@/components/ui/separator";
import { Tooltip, TooltipContent, TooltipProvider, TooltipTrigger } from "@/components/ui/tooltip";

const navItems = [
  { href: "/chat", label: "AI 채팅", icon: MessageSquare, enabled: true },
  { href: "/dashboard", label: "대시보드", icon: LayoutDashboard, enabled: false },
  { href: "/customers", label: "고객 관리", icon: Users, enabled: false },
  { href: "/inventory", label: "재고 관리", icon: Package, enabled: false },
  { href: "/sales", label: "매출장", icon: Receipt, enabled: false },
];

const bottomItems = [
  { href: "/settings", label: "설정", icon: Settings, enabled: false },
];

export function Sidebar() {
  const pathname = usePathname();

  return (
    <TooltipProvider delayDuration={0}>
      <aside className="flex w-56 flex-col border-r bg-muted/30">
        <div className="p-4">
          <h2 className="text-lg font-bold">Crop-Dock</h2>
        </div>
        <Separator />
        <nav className="flex flex-1 flex-col gap-1 p-2">
          {navItems.map((item) => {
            const Icon = item.icon;
            const active = pathname.startsWith(item.href);

            if (!item.enabled) {
              return (
                <Tooltip key={item.href}>
                  <TooltipTrigger asChild>
                    <span className="flex items-center gap-3 rounded-lg px-3 py-2 text-sm text-muted-foreground/50 cursor-not-allowed">
                      <Icon className="size-4" />
                      {item.label}
                    </span>
                  </TooltipTrigger>
                  <TooltipContent side="right">준비 중</TooltipContent>
                </Tooltip>
              );
            }

            return (
              <Link
                key={item.href}
                href={item.href}
                className={cn(
                  "flex items-center gap-3 rounded-lg px-3 py-2 text-sm transition-colors",
                  active ? "bg-primary/10 text-primary font-medium" : "text-muted-foreground hover:bg-muted hover:text-foreground",
                )}
              >
                <Icon className="size-4" />
                {item.label}
              </Link>
            );
          })}
        </nav>
        <Separator />
        <div className="p-2">
          {bottomItems.map((item) => {
            const Icon = item.icon;
            return (
              <Tooltip key={item.href}>
                <TooltipTrigger asChild>
                  <span className="flex items-center gap-3 rounded-lg px-3 py-2 text-sm text-muted-foreground/50 cursor-not-allowed">
                    <Icon className="size-4" />
                    {item.label}
                  </span>
                </TooltipTrigger>
                <TooltipContent side="right">준비 중</TooltipContent>
              </Tooltip>
            );
          })}
        </div>
      </aside>
    </TooltipProvider>
  );
}
```

- [ ] **Step 4: web/src/app/(app)/layout.tsx 작성 — 인증 가드 + 공통 레이아웃**

```tsx
"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { Topbar } from "@/components/topbar";
import { Sidebar } from "@/components/sidebar";
import { type AuthUser, fetchMe, getAccessToken } from "@/lib/auth";

export default function AppLayout({ children }: { children: React.ReactNode }) {
  const router = useRouter();
  const [user, setUser] = useState<AuthUser | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const token = getAccessToken();
    if (!token) {
      router.replace("/login");
      return;
    }
    fetchMe()
      .then(setUser)
      .catch(() => router.replace("/login"))
      .finally(() => setLoading(false));
  }, [router]);

  if (loading || !user) {
    return (
      <div className="flex h-screen items-center justify-center">
        <span className="text-muted-foreground">로딩 중...</span>
      </div>
    );
  }

  return (
    <div className="flex h-screen flex-col">
      <Topbar user={user} />
      <div className="flex flex-1 overflow-hidden">
        <Sidebar />
        <main className="flex-1 overflow-auto">{children}</main>
      </div>
    </div>
  );
}
```

- [ ] **Step 5: web/src/app/(app)/chat/page.tsx 작성 — 플레이스홀더**

```tsx
import { MessageSquare } from "lucide-react";

export default function ChatPage() {
  return (
    <div className="flex h-full flex-col items-center justify-center gap-4 text-muted-foreground">
      <MessageSquare className="size-12" />
      <h2 className="text-xl font-medium">AI 채팅</h2>
      <p className="text-sm">Phase 2에서 구현 예정입니다.</p>
    </div>
  );
}
```

- [ ] **Step 6: 브라우저에서 전체 흐름 테스트**

1. `http://localhost:3000` 접속 → 로그인 페이지로 리다이렉트
2. STORE001 / admin / admin123 로그인 → `/chat` 진입
3. 상단바에 "테스트 농약사" + "관리자" 표시 확인
4. 사이드바에 "AI 채팅" 활성화, 나머지 메뉴 비활성(hover 시 "준비 중") 확인
5. 로그아웃 버튼 클릭 → 로그인 페이지로 이동

- [ ] **Step 7: 커밋**

```bash
git add web/src/components/topbar.tsx web/src/components/sidebar.tsx web/src/app/\(app\)/
git commit -m "feat: 공통 레이아웃 (상단바 + 사이드바) 및 채팅 플레이스홀더"
```

---

## File Map (전체)

```
crop-dock/
├── api/
│   ├── app/
│   │   ├── __init__.py
│   │   ├── main.py              ← FastAPI 앱 + CORS + 라우터 등록
│   │   ├── config.py            ← 환경변수 설정 (Pydantic Settings)
│   │   ├── database.py          ← SQLAlchemy async engine + get_db
│   │   ├── seed.py              ← 테스트 시드 데이터
│   │   ├── models/
│   │   │   ├── __init__.py
│   │   │   ├── store.py         ← Store 모델
│   │   │   └── user.py          ← User 모델
│   │   ├── schemas/
│   │   │   ├── __init__.py
│   │   │   └── auth.py          ← 인증 요청/응답 스키마
│   │   ├── routers/
│   │   │   ├── __init__.py
│   │   │   └── auth.py          ← /auth/login, /refresh, /me
│   │   └── services/
│   │       ├── __init__.py
│   │       └── auth.py          ← JWT 생성/검증, 비밀번호 해시
│   ├── tests/
│   │   ├── __init__.py
│   │   └── test_auth.py         ← 인증 엔드포인트 테스트
│   ├── alembic/                 ← DB 마이그레이션
│   ├── alembic.ini
│   ├── requirements.txt
│   ├── Dockerfile
│   └── .env.example
├── web/
│   └── src/
│       ├── app/
│       │   ├── layout.tsx       ← 루트 레이아웃 (lang="ko")
│       │   ├── page.tsx         ← /login으로 리다이렉트
│       │   ├── login/
│       │   │   └── page.tsx     ← 로그인 페이지
│       │   └── (app)/
│       │       ├── layout.tsx   ← 인증 가드 + 상단바 + 사이드바
│       │       └── chat/
│       │           └── page.tsx ← AI 채팅 플레이스홀더
│       ├── components/
│       │   ├── ui/              ← shadcn/ui 컴포넌트
│       │   ├── login-form.tsx
│       │   ├── topbar.tsx
│       │   └── sidebar.tsx
│       └── lib/
│           ├── utils.ts         ← cn() 유틸
│           ├── api.ts           ← API fetch 래퍼
│           └── auth.ts          ← 토큰 관리 + login/logout
├── docker-compose.yml
├── CLAUDE.md
└── .gitignore
```
