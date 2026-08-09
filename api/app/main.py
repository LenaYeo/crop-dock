from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.routers.auth import router as auth_router
from app.routers.chat import router as chat_router
from app.routers.customers import router as customers_router
from app.routers.dashboard import router as dashboard_router
from app.routers.inventory import router as inventory_router
from app.routers.memos import router as memos_router
from app.routers.sales import router as sales_router

app = FastAPI(title="Crop-Dock API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router)
app.include_router(chat_router)
app.include_router(customers_router)
app.include_router(dashboard_router)
app.include_router(inventory_router)
app.include_router(memos_router)
app.include_router(sales_router)


@app.get("/health")
async def health():
    return {"status": "ok"}
