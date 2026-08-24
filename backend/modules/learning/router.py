"""学习模块 API 路由

数据源已从写死的占位改为合并知识库（见 knowledge.py）。
推荐/检索均基于知识卡片与问答对。

同时新增 B 站金融学习视频接口，用于进阶学习页替换演示数据。
"""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Optional, List
import random

from .knowledge import get_cards, render_card, render_qa, search
from .data import filter_bilibili_videos, get_bilibili_video_by_bvid, get_bilibili_videos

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


class VideoResource(BaseModel):
    bvid: str
    title: str
    creator: str
    platform: str
    url: str
    level: str
    topics: List[str]
    summary: str
    key_points: List[str]
    duration: str


class VideoListResponse(BaseModel):
    videos: List[VideoResource]
    total: int
    source: str = "bilibili_finance_learning_videos_all.json"


# ── API ──

@router.get("/recommend", response_model=RecommendResponse)
def recommend_topics(count: int = 3, theme: str = ""):
    """返回 N 个推荐学习话题（从知识卡片库采样，可按主题筛选）"""
    count = max(0, count)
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


@router.get("/videos", response_model=VideoListResponse)
def list_learning_videos(
    level: str = "",
    topic: str = "",
    keyword: str = "",
    limit: int = 100,
):
    """返回 B 站金融学习视频，可按阶段、主题、关键词筛选"""
    videos = filter_bilibili_videos(level=level, topic=topic, keyword=keyword)
    videos = videos[: max(0, limit)]
    return VideoListResponse(
        videos=[VideoResource(**v) for v in videos],
        total=len(videos),
    )


@router.get("/videos/recommend", response_model=VideoListResponse)
def recommend_learning_videos(
    level: str = "L1",
    count: int = 6,
):
    """按学习阶段推荐视频"""
    count = max(0, count)
    videos = filter_bilibili_videos(level=level)
    selected = random.sample(videos, min(count, len(videos))) if videos else []
    return VideoListResponse(
        videos=[VideoResource(**v) for v in selected],
        total=len(selected),
    )


@router.get("/videos/{bvid}", response_model=VideoResource)
def get_learning_video(bvid: str):
    """按 bvid 获取单个视频详情"""
    video = get_bilibili_video_by_bvid(bvid)
    if not video:
        raise HTTPException(status_code=404, detail="视频不存在")
    return VideoResource(**video)
