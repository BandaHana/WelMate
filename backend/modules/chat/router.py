"""智能对话模块 - 基于 DeepSeek 大模型的理财问答 API"""

from fastapi import APIRouter
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from typing import Optional

from backend.config import DEFAULT_MODEL
from backend.services.llm import get_financial_advice, get_financial_advice_stream

router = APIRouter()


# ── 请求/响应模型 ──

class ChatRequest(BaseModel):
    message: str
    model: Optional[str] = None          # 可选：指定模型名
    api_key: Optional[str] = None        # 可选：用户本次填写的 DeepSeek API Key
    reasoning_effort: Optional[str] = None  # 可选：low / medium / high


class ChatResponse(BaseModel):
    reply: str
    model: str


# ── API ──

@router.post("/advice", response_model=ChatResponse)
def chat_advice(req: ChatRequest):
    """非流式理财问答：发送问题 → 返回完整回答"""
    model = req.model or DEFAULT_MODEL
    reply = get_financial_advice(
        req.message,
        model=model,
        api_key=req.api_key,
        reasoning_effort=req.reasoning_effort,
    )
    return ChatResponse(reply=reply, model=model)


@router.post("/advice/stream")
def chat_advice_stream(req: ChatRequest):
    """流式理财问答：发送问题 → SSE 流式返回回答"""
    model = req.model or DEFAULT_MODEL
    return StreamingResponse(
        get_financial_advice_stream(
            req.message,
            model=model,
            api_key=req.api_key,
            reasoning_effort=req.reasoning_effort,
        ),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
