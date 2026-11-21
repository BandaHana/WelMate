"""学习模块 API 路由

数据源已从写死的占位改为合并知识库（见 knowledge.py）。
推荐/检索均基于知识卡片与问答对。

同时新增 B 站金融学习视频接口，用于进阶学习页替换演示数据。
"""

from fastapi import APIRouter, HTTPException, Depends, Query
from pydantic import BaseModel
from typing import Optional, List
import random

from .knowledge import get_card, get_cards, render_card, render_qa, search
from .data import filter_bilibili_videos, get_bilibili_video_by_bvid, get_bilibili_videos
from .recommendation import select_cards
from ...identity import learner_id
from ...database import get_db
from ...models import LearningProgress, KnowledgeCard, VideoProgress
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from typing import Literal

Level = Literal["", "L1", "L1.5", "L2", "L2.5", "L3"]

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
    prev_id: str = ""
    prev_title: str = ""
    next_id: str = ""
    next_title: str = ""
    suggestions: List[str] = []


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
    learning_topics: List[str] = []
    checked_at: str | None = None
    published_at: str | None = None
    audit_status: str = 'pending'
    audit_note: str = ''


class VideoListResponse(BaseModel):
    videos: List[VideoResource]
    total: int
    source: str = "bilibili_finance_learning_videos_all.json"


# ── API ──

@router.get("/recommend", response_model=RecommendResponse)
def recommend_topics(count: int = Query(3, ge=0, le=30), theme: str = "", level: Level = "",
                     exclude: str = "", learner: str = Depends(learner_id), db: Session = Depends(get_db)):
    """返回 N 个推荐学习话题（从知识卡片库采样，可按主题筛选）"""
    cards = get_cards()
    learned = [r.card_id for r in db.query(LearningProgress).filter_by(learner_id=learner).all()]
    from ..simulation.service import statistics
    weak = [r['theme'] for r in statistics(db,learner)['review_topics']]
    selected = select_cards(cards, count, level, theme, exclude.split(','), learned, weak)
    topics = [TopicResponse(**render_card(c)) for c in selected]

    # 兜底：知识库为空(文件缺失/全坏)时也给出可读提示，而非空列表
    if not cards:
        topics = [TopicResponse(
            id="",
            title="知识库暂不可用",
            summary="知识库文件缺失或为空，请检查后端 knowledge_base/ 目录",
            content="请确认 all_knowledge_base.jsonl 已就位后重启后端。",
        )]
    return RecommendResponse(topics=topics)


@router.get("/themes")
def themes():
    from .knowledge import get_theme_options
    from .topics import TOPICS
    return {"themes": sorted(set(get_theme_options()) | set(TOPICS))}


@router.get('/related')
def related(theme: str, level: Level = ''):
    return {'cards': [render_card(c) for c in select_cards(get_cards(),6,level,theme)]}


@router.get("/cards/{card_id}", response_model=TopicResponse)
def card_detail(card_id: str, db: Session = Depends(get_db)):
    card = get_card(card_id, db)
    if card is None:
        raise HTTPException(404, "知识卡片不存在")
    return render_card(card)


@router.get("/progress")
def progress(learner: str = Depends(learner_id), db: Session = Depends(get_db)):
    rows = (
        db.query(LearningProgress, KnowledgeCard.id, KnowledgeCard.title, KnowledgeCard.module_theme, KnowledgeCard.difficulty)
        .outerjoin(KnowledgeCard, LearningProgress.card_id == KnowledgeCard.id)
        .filter(LearningProgress.learner_id == learner)
        .order_by(LearningProgress.learned_at.desc())
        .all()
    )
    records = []
    for learned, card_id, title, module_theme, difficulty in rows:
        record = {"card_id": learned.card_id, "learned_at": learned.learned_at}
        if card_id is not None:
            record.update(title=title, module_theme=module_theme, difficulty=difficulty)
        records.append(record)
    return {"total": len(records), "records": records}


@router.put("/progress/{card_id}")
def mark_learned(card_id: str, learner: str = Depends(learner_id), db: Session = Depends(get_db)):
    if db.get(KnowledgeCard, card_id) is None:
        raise HTTPException(404, "知识卡片不存在")
    if db.get(LearningProgress, (learner, card_id)) is None:
        db.add(LearningProgress(learner_id=learner, card_id=card_id))
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            if db.get(LearningProgress, (learner, card_id)) is None:
                raise
    return {"card_id": card_id, "learned": True}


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
        suggestions=['复利','分散投资','基金','风险与收益'],
    )


@router.get('/search')
def search_knowledge(keyword: str):
    results=search(keyword)[:10]
    return {'results':results,'suggestions':[] if results else ['复利','分散投资','基金','风险与收益']}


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


class VideoState(BaseModel):
    completed: bool | None = None
    favorite: bool | None = None
    later: bool | None = None


@router.get('/videos/progress')
def video_progress(learner: str = Depends(learner_id), db: Session = Depends(get_db)):
    rows=db.query(VideoProgress).filter_by(learner_id=learner).all()
    return {'records':[dict(bvid=r.bvid,completed=r.completed,favorite=r.favorite,later=r.later,updated_at=r.updated_at) for r in rows]}


@router.put('/videos/{bvid}/progress')
def save_video_progress(bvid: str, req: VideoState, learner: str = Depends(learner_id), db: Session = Depends(get_db)):
    if get_bilibili_video_by_bvid(bvid) is None:
        raise HTTPException(404,'视频不存在或已退出目录')
    changes=req.model_dump(exclude_none=True)
    row=db.get(VideoProgress,(learner,bvid))
    if row is None:
        row=VideoProgress(learner_id=learner,bvid=bvid);db.add(row)
    for field,value in changes.items():setattr(row,field,value)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        row=db.get(VideoProgress,(learner,bvid))
        if row is None:raise
        for field,value in changes.items():setattr(row,field,value)
        db.commit()
    return dict(bvid=row.bvid,completed=row.completed,favorite=row.favorite,later=row.later)


@router.get("/videos/{bvid}", response_model=VideoResource)
def get_learning_video(bvid: str):
    """按 bvid 获取单个视频详情"""
    video = get_bilibili_video_by_bvid(bvid)
    if not video:
        raise HTTPException(status_code=404, detail="视频不存在")
    return VideoResource(**video)
