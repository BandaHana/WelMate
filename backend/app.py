"""FastAPI 应用入口 - 注册所有模块路由"""

from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from .database import init_db
from .modules.learning.router import router as learning_router
from .modules.advanced.router import router as advanced_router
from .modules.simulation.router import router as simulation_router
from .modules.decision.router import router as decision_router
from .modules.chat.router import router as chat_router
from .modules.assessment.router import router as assessment_router

@asynccontextmanager
async def lifespan(app):
    init_db()
    from .seed_knowledge import ensure_seeded
    from .modules.learning.knowledge import get_counts
    ensure_seeded()
    if not get_counts()["knowledge_card"]:
        raise RuntimeError("知识库为空，后端无法启动")
    yield


app = FastAPI(title="WelMate 财伴", version="0.1.0", lifespan=lifespan)

# CORS —— 让 Streamlit 能跨域调 API
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 注册四大模块路由
app.include_router(learning_router, prefix="/api/v1/learning", tags=["基础认知"])
app.include_router(advanced_router, prefix="/api/v1/advanced", tags=["进阶学习"])
app.include_router(simulation_router, prefix="/api/v1/simulation", tags=["模拟判断"])
app.include_router(decision_router, prefix="/api/v1/decision", tags=["决策辅助"])
app.include_router(chat_router, prefix="/api/v1/chat", tags=["智能对话"])
app.include_router(assessment_router, prefix="/api/v1/assessment", tags=["用户定级"])


@app.get("/health")
def health():
    from .modules.learning.knowledge import get_counts
    counts = get_counts()
    if not counts["knowledge_card"]:
        raise HTTPException(503, "知识库尚未就绪")
    return {"status": "ok", "knowledge_counts": counts}


@app.get("/")
def root():
    return {"message": "WelMate 财伴 API 运行中"}
