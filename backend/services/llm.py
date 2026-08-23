"""大模型 API 服务 - 封装 OpenAI 兼容客户端调用 DeepSeek"""

from __future__ import annotations

import os
from typing import Generator

from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()

SYSTEM_PROMPT = """你是一位专业的、冷静的、客观的个人理财顾问，名叫"财伴"。
你的回答必须：
1. 通俗易懂，适合初学者理解。
2. 包含必要的风险提示。
3. 如果不是金融理财问题，请礼貌地拒绝回答，并引导用户询问理财知识。"""


def _resolve_api_key(api_key: str | None = None) -> str:
    key = (api_key or os.getenv("DEEPSEEK_API_KEY") or "").strip()
    if not key:
        raise ValueError("未填写 API Key，且环境变量 DEEPSEEK_API_KEY 也为空")
    return key


def _get_client(api_key: str | None = None) -> OpenAI:
    """创建 DeepSeek 客户端：优先使用用户本次输入的 API Key，否则回退到环境变量"""
    return OpenAI(
        api_key=_resolve_api_key(api_key),
        base_url=os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com"),
    )


def _default_model() -> str:
    return os.getenv("DEFAULT_MODEL", "deepseek-v4-flash")


def _completion_kwargs(
    *,
    model: str | None,
    reasoning_effort: str | None,
    messages: list[dict],
    stream: bool,
) -> dict:
    kwargs = {
        "model": model or _default_model(),
        "messages": messages,
        "temperature": 0.3,
        "stream": stream,
    }
    if reasoning_effort:
        kwargs["extra_body"] = {"reasoning_effort": reasoning_effort}
    return kwargs


def get_financial_advice(
    user_question: str,
    model: str | None = None,
    api_key: str | None = None,
    reasoning_effort: str | None = None,
) -> str:
    """向 DeepSeek 发送理财问题，返回 AI 回答"""
    if not user_question or len(user_question.strip()) == 0:
        return "请提出一个具体的理财问题哦。"

    try:
        client = _get_client(api_key)
        response = client.chat.completions.create(
            **_completion_kwargs(
                model=model,
                reasoning_effort=reasoning_effort,
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": user_question.strip()},
                ],
                stream=False,
            )
        )
        return response.choices[0].message.content

    except Exception as e:
        return f"哎呀，我暂时无法回答这个问题（API 连接错误：{str(e)}）。请检查网络或稍后再试。"


def get_financial_advice_stream(
    user_question: str,
    model: str | None = None,
    api_key: str | None = None,
    reasoning_effort: str | None = None,
) -> Generator[str, None, None]:
    """流式版本的理财问答——返回迭代器，逐块吐出文本"""
    if not user_question or len(user_question.strip()) == 0:
        yield "请提出一个具体的理财问题哦。"
        return

    try:
        client = _get_client(api_key)
        stream = client.chat.completions.create(
            **_completion_kwargs(
                model=model,
                reasoning_effort=reasoning_effort,
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": user_question.strip()},
                ],
                stream=True,
            )
        )
        for chunk in stream:
            delta = chunk.choices[0].delta
            if delta and delta.content:
                yield delta.content

    except Exception as e:
        yield f"哎呀，我暂时无法回答这个问题（API 连接错误：{str(e)}）。请检查网络或稍后再试。"
