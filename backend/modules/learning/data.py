"""模块1: 基础理财认知 - 知识数据源

原为写死的 5 条占位内容，现已改为读取合并在 knowledge_base/ 下的
all_knowledge_base.jsonl（289 张知识卡片 + 205 问答对等，共 710 条）。
本文件作为向后兼容的薄封装，具体解析逻辑见 knowledge.py。
路由层已直接调用 knowledge.py，保留本模块以便测试/复用。
"""

from .knowledge import get_cards, get_qa_pairs, get_rag_chunks, render_card, render_qa, search


def get_all_topics():
    """返回全部知识卡片（已渲染为 .chat 返回值形状）"""
    return [render_card(c) for c in get_cards()]


def search_topics(keyword: str) -> list:
    """按关键词模糊匹配，返回排序后的知识卡片/问答渲染结果"""
    return search(keyword)