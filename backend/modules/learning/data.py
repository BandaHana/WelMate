"""学习模块数据源

原为写死的 5 条占位内容，现已改为读取合并在 knowledge_base/ 下的
all_knowledge_base.jsonl（289 张知识卡片 + 205 问答对等，共 710 条）。
本文件作为向后兼容的薄封装，具体解析逻辑见 knowledge.py。
路由层已直接调用 knowledge.py，保留本模块以便测试/复用。

同时，本文件也负责读取 learning/data/ 下的 B 站金融学习视频 JSON，
用于替换前端进阶学习页里的演示视频数据。
"""

import json
from functools import lru_cache
from pathlib import Path

from .knowledge import get_cards, get_qa_pairs, get_rag_chunks, render_card, render_qa, search


CURRENT_DIR = Path(__file__).resolve().parent
VIDEO_DATA_PATH = CURRENT_DIR / "data" / "bilibili_finance_learning_videos_all.json"
VIDEO_AUDIT_PATH = CURRENT_DIR / 'data' / 'video_audit.json'


def get_all_topics():
    """返回全部知识卡片（已渲染为 .chat 返回值形状）"""
    return [render_card(c) for c in get_cards()]


def search_topics(keyword: str) -> list:
    """按关键词模糊匹配，返回排序后的知识卡片/问答渲染结果"""
    return search(keyword)


@lru_cache(maxsize=1)
def get_bilibili_videos() -> list[dict]:
    """读取全部 B 站金融学习视频资源"""
    if not VIDEO_DATA_PATH.exists():
        return []

    with open(VIDEO_DATA_PATH, "r", encoding="utf-8") as f:
        data = json.load(f)

    if not isinstance(data, list):
        return []

    from .topics import topic_tags
    audit = json.loads(VIDEO_AUDIT_PATH.read_text(encoding="utf-8")) if VIDEO_AUDIT_PATH.exists() else {}
    result=[]
    for video in data:
        check=audit.get(video['bvid'],{})
        if check.get('status') in ('unavailable','metadata_mismatch'):
            continue
        tags=topic_tags(' '.join([video['title'],*video.get('topics',[])]))
        result.append({**video,'learning_topics':tags,'checked_at':check.get('checked_at'),
                       'published_at':check.get('published_at'),'audit_status':check.get('status','pending'),
                       'audit_note':check.get('note','链接、元数据和内容适宜性待核查。')})
    return result


def filter_bilibili_videos(
    level: str = "",
    topic: str = "",
    keyword: str = "",
) -> list[dict]:
    """按阶段、主题或关键词筛选视频"""
    videos = get_bilibili_videos()

    if level:
        videos = [v for v in videos if v.get("level") == level]

    if topic:
        videos = [
            v for v in videos
            if any(topic == t for t in v.get("topics", []))
        ]

    if keyword:
        videos = [
            v for v in videos
            if keyword in v.get("title", "")
            or keyword in v.get("summary", "")
            or any(keyword in t for t in v.get("topics", []))
        ]

    return videos


def get_bilibili_video_by_bvid(bvid: str) -> dict | None:
    """按 bvid 获取单个视频"""
    for video in get_bilibili_videos():
        if video.get("bvid") == bvid:
            return video
    return None
