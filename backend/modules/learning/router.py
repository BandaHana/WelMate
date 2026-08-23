"""模块1: 基础理财认知 - API 路由

数据源已从写死的占位改为合并知识库（见 knowledge.py）。
推荐/检索均基于知识卡片与问答对。
"""

from fastapi import APIRouter
from pydantic import BaseModel
from typing import Optional, List
import random

from .knowledge import get_cards, render_card, render_qa, search

router = APIRouter()


# ── 请求/响应模型 ──
class ChatRequest(BaseModel):
    message: str


class TopicResponse(BaseModel):
    id: str
    title: str
    summary: str
    content: str
    difficulty: str = ""
    module_theme: str = ""
    quiz_question: str = ""
    quiz_answer: str = ""
    quiz_explanation: str = ""
    theory_source: str = ""


class RecommendResponse(BaseModel):
    topics: List[TopicResponse]
    source: str = "权威教材骨架 + 官方投教权威兜底"


# ── API ──

@router.get("/recommend", response_model=RecommendResponse)
def recommend_topics(count: int = 3, theme: str = ""):
    """返回 N 个推荐学习话题（从知识卡片库采样，可按主题筛选）"""
    cards = get_cards()
    if theme:
        cards = [c for c in cards if c.get("module_theme") == theme]
    selected = random.sample(cards, min(count, len(cards)))
    topics = [TopicResponse(**render_card(c)) for c in selected]

    # 兜底：知识库为空(文件缺失/全坏)时也给出可读提示，而非空列表
    if not topics:
        topics = [TopicResponse(
            id="",
            title="知识库暂不可用",
            summary="知识库文件缺失或为空，请检查后端 knowledge_base/ 目录",
            content="请确认 all_knowledge_base.jsonl 已就位后重启后端。",
        )]
    return RecommendResponse(topics=topics)


@router.post("/chat", response_model=TopicResponse)
def chat_learn(req: ChatRequest):
    """用户输入关键词 → 检索知识卡片/问答对，返回最优命中的结构化讲解"""
    results = search(req.message)
    if results:
        return TopicResponse(**results[0])
    return TopicResponse(
        id="",
        title="未找到相关结果",
        summary=f"关于「{req.message}」暂无收录内容，建议换个关键词试试",
        content="知识库持续更新中……",
    )
