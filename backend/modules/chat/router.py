"""智能对话模块 - 基于 DeepSeek 大模型的理财问答 API"""

from fastapi import APIRouter
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from typing import Optional

from backend.services.llm import get_financial_advice, get_financial_advice_stream

router = APIRouter()


# ── 请求/响应模型 ──

class ChatRequest(BaseModel):
    message: str
    model: Optional[str] = None  # 可选：指定模型名


class ChatResponse(BaseModel):
    reply: str
    model: str


# ── API ──

@router.post("/advice", response_model=ChatResponse)
def chat_advice(req: ChatRequest):
    """非流式理财问答：发送问题 → 返回完整回答"""
    reply = get_financial_advice(req.message, req.model)
    # 从回复中摘出实际使用的模型名（简化处理）
    return ChatResponse(reply=reply, model=req.model or "deepseek-chat")


@router.post("/advice/stream")
def chat_advice_stream(req: ChatRequest):
    """流式理财问答：发送问题 → SSE 流式返回回答"""
    return StreamingResponse(
        get_financial_advice_stream(req.message, req.model),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
