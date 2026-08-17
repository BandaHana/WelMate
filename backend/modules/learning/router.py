"""模块1: 基础理财认知 - API 路由"""

from fastapi import APIRouter
from pydantic import BaseModel
from typing import Optional, List
import random

from .data import get_all_topics, search_topics

router = APIRouter()


# ── 请求/响应模型 ──
class ChatRequest(BaseModel):
    message: str


class TopicResponse(BaseModel):
    id: int
    title: str
    summary: str
    content: str


class RecommendResponse(BaseModel):
    topics: List[TopicResponse]
    source: str = "《小狗钱钱》《富爸爸穷爸爸》等经典理财教材"


# ── API ──

@router.get("/recommend", response_model=RecommendResponse)
def recommend_topics(count: int = 3):
    """返回 N 个推荐学习话题（模拟 LLM 推荐）"""
    all_topics = get_all_topics()
    selected = random.sample(all_topics, min(count, len(all_topics)))
    topics = [TopicResponse(**t) for t in selected]
    return RecommendResponse(topics=topics)


@router.post("/chat", response_model=TopicResponse)
def chat_learn(req: ChatRequest):
    """用户输入关键词 → 返回匹配的理财知识点"""
    results = search_topics(req.message)
    if results:
        return TopicResponse(**results[0])
    return TopicResponse(
        id=0,
        title="未找到相关结果",
        summary=f"关于「{req.message}」暂无收录内容，建议换个关键词试试",
        content="知识库持续更新中……",
    )
