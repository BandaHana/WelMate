"""模块1: 基础理财认知 - 半引导式AI知识学习 + AI 智能问答"""

import sys
from pathlib import Path

import streamlit as st
from frontend import api_client as httpx

sys.path.insert(0, str(Path(__file__).parent.parent))
from components import LEVEL_META, get_user_level  # noqa: E402

from frontend.config import api_url
LEARNING_API = api_url("learning")
CHAT_API = api_url("chat")
import os
AI_MODEL = os.getenv("DEFAULT_MODEL", "deepseek-flash")
REASONING_LEVELS = {"低": "low", "高": "high", "最高": "max"}

_user_level = get_user_level()


def _reset_quiz_visibility():
    """开始一次新学习时，重置答案/解析的显示状态"""
    for key in list(st.session_state.keys()):
        if key.startswith("quiz_visible_"):
            del st.session_state[key]

# ═══════════ 顶部：标题（左） + AI 智能问答（右，搜索框样式，对话后展开） ═══════════
top_left, top_right = st.columns([1, 1], gap="medium")

with top_left:
    st.title("基础理财认知")
    if _user_level and _user_level in LEVEL_META:
        _m = LEVEL_META[_user_level]
        st.markdown(
            f"> {_m['emoji']} 当前等级 **{_user_level} · {_m['label']}**"
        )
    else:
        st.markdown("> 半引导式 AI 知识学习 · 知识源自经典理财教材")

with top_right:
    st.subheader("AI 智能问答")
    st.caption(f"{AI_MODEL} · 知识库增强问答")

    # ── AI 对话状态 ──
    if "ai_enabled" not in st.session_state:
        st.session_state.ai_enabled = False
    if "ai_chat_history" not in st.session_state:
        st.session_state.ai_chat_history = []  # [(role, content), ...]
    if "ai_q_key" not in st.session_state:
        st.session_state.ai_q_key = 0  # 每次发送后自增，清空输入条
    if "ai_expander" not in st.session_state:
        st.session_state.ai_expander = False  # 对话区折叠状态

    def _force_ai_expand():
        """AI 回复后自动展开对话区（表单提交回调，先于脚本运行，避免修改已实例化的 widget）"""
        st.session_state.ai_expander = True

    if not st.session_state.ai_enabled:
        st.write("点击开始后，输入你的 DeepSeek API Key 即可对话。")
        if st.button("使用 AI 问答", type="primary", use_container_width=True):
            st.session_state.ai_enabled = True
            st.rerun()
    else:
        # ── 对话记录：可折叠（AI 回复后自动展开，可手动收起成一个小框）──
        if st.session_state.ai_chat_history:
            with st.expander("AI 对话记录", key="ai_expander", on_change="rerun"):
                # 内置滑动窗口：对话在固定高度内滚动，页面不会被撑高
                with st.container(height=360, border=True):
                    for idx, (role, content) in enumerate(st.session_state.ai_chat_history):
                        with st.chat_message(role):
                            st.markdown(content)
                            for number, source in enumerate(st.session_state.get("ai_sources", {}).get(idx, []), 1):
                                st.caption(f"[{number}] {source['id']} · {source['title']} · {source['source']}")

        # ── API Key + 推理程度 + 问题输入 ──
        with st.form("ai_question_form", border=False):
            api_key = st.text_input(
                "DeepSeek API Key",
                type="password",
                placeholder="sk-...",
                key="ai_api_key",
                help="留空则尝试使用后端环境变量 DEEPSEEK_API_KEY",
            )
            reasoning_label = st.selectbox(
                "推理程度",
                list(REASONING_LEVELS.keys()),
                index=1,
                key="ai_reasoning",
            )

            ai_q_col, ai_b_col = st.columns([5, 1])
            with ai_q_col:
                ai_question = st.text_input(
                    "输入你的金融问题",
                    placeholder="例如：怎么开始理财？",
                    label_visibility="collapsed",
                    key=f"ai_question_{st.session_state.ai_q_key}",
                )
            with ai_b_col:
                ai_send = st.form_submit_button(
                    "发送",
                    type="primary",
                    use_container_width=True,
                    on_click=_force_ai_expand,
                )

        if ai_send and ai_question.strip():
            payload = {
                "message": ai_question.strip(),
                "model": AI_MODEL,
                "reasoning_effort": REASONING_LEVELS.get(reasoning_label, "high"),
                "level": _user_level or "",
                "history": [{"role":role, "content":content[:8000]} for role,content in st.session_state.ai_chat_history[-12:]],
            }
            if api_key.strip():
                payload["api_key"] = api_key.strip()

            st.session_state.ai_chat_history.append(("user", ai_question.strip()))
            sources = []
            try:
                reply = st.write_stream(httpx.stream_chat(f"{CHAT_API}/advice/stream", payload, sources))
            except Exception:
                reply = "AI 问答暂不可用，请检查连接或稍后重试。"
            st.session_state.setdefault("ai_sources", {})[len(st.session_state.ai_chat_history)] = sources
            st.session_state.ai_chat_history.append(("assistant", reply))
            st.session_state.ai_q_key += 1  # 清空输入条，等待下一次提问
            st.rerun()

st.divider()

# ═══════════ 下方：今日推荐学习 + 知识库检索（原有内容） ═══════════

# ── 初始化会话状态 ──
if "chat_history" not in st.session_state:
    st.session_state.chat_history = []  # 页面最下方最多保留一次问答记录 [(role, content), ...]

# ── 获取推荐选项（存 session_state，只有点「换一批」才刷新） ──
def _fetch_recommend():
    try:
        resp = httpx.get(f"{LEARNING_API}/recommend", params={"count":3, "level":_user_level or "", "theme":st.session_state.get("learning_theme", "全部").replace("全部", ""), "exclude":",".join(st.session_state.get("shown_topic_ids", []))}, timeout=5)
        resp.raise_for_status()
        topics = resp.json()["topics"]
        st.session_state.shown_topic_ids = (st.session_state.get("shown_topic_ids", []) + [t["id"] for t in topics])[-100:]
        return topics
    except Exception:
        return []

try:
    themes = httpx.get(f"{LEARNING_API}/themes", timeout=5).json()["themes"]
except Exception:
    themes = []
_review = st.session_state.pop('review_theme', None)
if _review in themes:
    st.session_state.learning_theme = _review
st.selectbox("学习主题", ["全部"] + themes, key="learning_theme")
st.caption('优先推荐未学、近期未展示且适合当前等级的内容；近期案例薄弱主题优先。')
if _review:
    try:
        related = httpx.get(f'{LEARNING_API}/related',params={'theme':_review,'level':_user_level or ''},timeout=5)
        related.raise_for_status()
        cards = related.json()['cards']
        if cards:
            st.session_state.chat_history = [('assistant', cards[0])]
            _reset_quiz_visibility()
    except Exception:
        st.warning('相关知识暂时无法加载，可用主题筛选或关键词继续学习。')
_signature = (_user_level, st.session_state.learning_theme)
if st.session_state.get("recommend_signature") != _signature:
    st.session_state.recommend_topics = []
    st.session_state.shown_topic_ids = []
    st.session_state.recommend_signature = _signature

if "recommend_topics" not in st.session_state or not st.session_state.recommend_topics:
    with st.spinner("正在为你推荐学习话题……"):
        st.session_state.recommend_topics = _fetch_recommend()

# ── 推荐选项卡片 + 换一批按钮 ──
rec_hdr = st.columns([5, 1], gap="small", vertical_alignment="center")
with rec_hdr[0]:
    st.subheader("推荐学习")
with rec_hdr[1]:
    if st.button("换一批", use_container_width=True):
        with st.spinner("换一批中……"):
            st.session_state.recommend_topics = _fetch_recommend()

st.markdown(
    """
    <style>
    button[data-testid="stBaseButton-tertiary"],
    button[data-testid="stBaseButton-tertiary"] p,
    button[kind="tertiary"],
    button[kind="tertiary"] p {
        font-weight: 700 !important;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

recommend_topics = st.session_state.recommend_topics
if not recommend_topics:
    st.warning("暂时没有推荐内容。请确认后端已启动：在项目目录运行 `uv run python main.py` 后刷新页面。")
cols = st.columns(3)
for i, topic in enumerate(recommend_topics):
    with cols[i]:
        with st.container(border=True):
            if st.button(topic["title"], key=f"rec_{i}", type="tertiary", use_container_width=True):
                _reset_quiz_visibility()
                st.session_state.chat_history = [("user", f"我想学习：{topic['title']}")]
                with st.spinner("加载中……"):
                    try:
                        resp = httpx.post(
                            f"{LEARNING_API}/chat",
                            json={"message": topic["title"]},
                            timeout=5,
                        )
                        resp.raise_for_status()
                        data = resp.json()
                    except Exception as e:
                        data = {
                            "title": "请求失败",
                            "content": f"无法连接后端服务：{e}",
                        }
                st.session_state.chat_history.append((
                    "assistant",
                    {
                        "id": data.get("id", ""),
                        "difficulty": data.get("difficulty", ""),
                        "title": data.get("title", ""),
                        "content": data.get("content", ""),
                        "quiz_question": data.get("quiz_question", ""),
                        "quiz_answer": data.get("quiz_answer", ""),
                        "quiz_explanation": data.get("quiz_explanation", ""),
                        "theory_source": data.get("theory_source", ""),
                    },
                ))
                st.rerun()

st.divider()

# ── 知识库检索对话框 ──
st.subheader("输入你感兴趣的理财知识点")

with st.form("kb_search_form", border=False):
    chat_col, btn_col = st.columns([5, 1])
    with chat_col:
        user_input = st.text_input("输入你感兴趣的理财知识点", placeholder="例如：复利、资产配置、基金定投……", label_visibility="collapsed")

    with btn_col:
        send = st.form_submit_button("发送", type="primary", use_container_width=True)

if send and user_input.strip():
    _reset_quiz_visibility()
    st.session_state.chat_history = [("user", user_input.strip())]
    with st.spinner("正在查询知识库……"):
        try:
            resp = httpx.get(f'{LEARNING_API}/search',params={'keyword':user_input.strip()},timeout=10)
            resp.raise_for_status()
            search_data=resp.json()
            st.session_state.kb_results=search_data['results']
            st.session_state.kb_suggestions=search_data['suggestions']
            data = search_data['results'][0] if search_data['results'] else {'title':'未找到可靠匹配','content':'可尝试下方建议知识点。'}
        except Exception as e:
            data = {"title": "请求失败", "content": f"无法连接后端服务：{e}"}
    st.session_state.chat_history.append((
        "assistant",
        {
            "id": data.get("id", ""),
                        "difficulty": data.get("difficulty", ""),
                        "title": data.get("title", ""),
            "content": data.get("content", ""),
            "quiz_question": data.get("quiz_question", ""),
            "quiz_answer": data.get("quiz_answer", ""),
            "quiz_explanation": data.get("quiz_explanation", ""),
            "theory_source": data.get("theory_source", ""),
        },
    ))
    st.rerun()

for suggestion in st.session_state.get('kb_suggestions',[]):
    if st.button('学习：'+suggestion,key='suggest_'+suggestion):
        result=httpx.post(f'{LEARNING_API}/chat',json={'message':suggestion},timeout=10)
        if result.is_success:
            st.session_state.chat_history=[('assistant',result.json())]
            st.session_state.kb_suggestions=[];st.rerun()
results=st.session_state.get('kb_results',[])
if len(results)>1:
    selected=st.selectbox('其他相关知识',results,format_func=lambda r:r['title'])
    if st.button('阅读选中的知识'):
        st.session_state.chat_history=[('assistant',selected)];_reset_quiz_visibility();st.rerun()

# ── 学习记录展示 ──
for i, (role, payload) in enumerate(st.session_state.chat_history):
    if role == "user":
        st.chat_message("user").write(payload)
        continue

    with st.chat_message("assistant"):
        if not isinstance(payload, dict):
            st.write(payload)
            continue

        title = payload.get("title", "")
        content = payload.get("content", "")
        quiz_answer = payload.get("quiz_answer", "")
        quiz_explanation = payload.get("quiz_explanation", "")
        theory_source = payload.get("theory_source", "")

        if title:
            st.markdown(f"## {title}")
        if content:
            st.markdown(content)

        if quiz_answer:
            visible_key = f"quiz_visible_{i}"
            if visible_key not in st.session_state:
                st.session_state[visible_key] = False

            toggle_label = "隐藏答案和解析" if st.session_state[visible_key] else "显示答案和解析"
            if st.button(toggle_label, key=f"quiz_toggle_{i}"):
                st.session_state[visible_key] = not st.session_state[visible_key]
                st.rerun()

            if st.session_state[visible_key]:
                st.markdown(f"**答案：** {quiz_answer}")
                if quiz_explanation:
                    st.markdown(f"**解析：** {quiz_explanation}")

        if payload.get("difficulty") and payload.get("id") and st.button("标记已学", key=f"learned_{i}"):
            try:
                result = httpx.put(f"{LEARNING_API}/progress/{payload['id']}", timeout=5)
                result.raise_for_status()
                st.success("已记录学习进度")
            except Exception:
                st.error("学习记录保存失败，请重试")

        if theory_source:
            st.caption(f"理论出处：{theory_source}")
        from backend.modules.learning.topics import topic_tags
        from frontend.pathways import topic_links
        if payload.get('id'):
            for tag in topic_tags(title)[:2]:
                st.caption('继续学习：'+tag)
                topic_links(tag,f'knowledge_{i}_{tag}')

# ── 底部知识来源声明 ──
st.divider()
st.caption("知识来源：《个人理财》、《货币经济学》、《西方经济学》等经典教材")

with st.expander("我的学习记录"):
    try:
        progress = httpx.get(f"{LEARNING_API}/progress", timeout=5)
        progress.raise_for_status()
        st.write(f"已学习 {progress.json()['total']} 个知识点")
        for record in progress.json()['records'][:20]:
            st.caption(f"{record['card_id']} · {record['learned_at']}")
    except Exception:
        st.caption("暂时无法加载学习记录")
