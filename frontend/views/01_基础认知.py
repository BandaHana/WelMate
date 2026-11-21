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
REASONING_LEVELS = {"低": "low", "高": "high", "最高": "max"}

_user_level = get_user_level()


def _reset_quiz_visibility():
    """开始一次新学习时，重置答案/解析的显示状态"""
    for key in list(st.session_state.keys()):
        if key.startswith("quiz_visible_"):
            del st.session_state[key]


def _show_knowledge(data, user_message=None):
    _reset_quiz_visibility()
    history = [("user", user_message)] if user_message else []
    st.session_state.chat_history = history + [("assistant", data)]


def _open_card(card_id):
    try:
        response = httpx.get(f"{LEARNING_API}/cards/{card_id}", timeout=5)
        if response.status_code == 404:
            st.warning("知识卡片已不在当前知识库中。")
            return
        response.raise_for_status()
        data = response.json()
    except Exception:
        st.error("知识卡片加载失败，请重试。")
        return
    _show_knowledge(data)
    st.rerun()


def _render_ai_assistant():
    st.subheader("AI 智能问答")
    # ── AI 对话状态 ──
    if "ai_enabled" not in st.session_state:
        st.session_state.ai_enabled = False
    if "ai_expander" not in st.session_state:
        st.session_state.ai_expander = False  # 对话区折叠状态

    def _submit_question():
        st.session_state.ai_expander = True
        st.session_state.ai_pending_question = st.session_state.ai_question.strip()
        st.session_state.ai_question = ""

    if not st.session_state.ai_enabled:
        if st.button("使用 AI 问答", type="primary", width="stretch"):
            st.session_state.ai_enabled = True
            st.rerun()
    else:
        try:
            response = httpx.get(f"{CHAT_API}/providers", timeout=5)
            response.raise_for_status()
            catalog = response.json()
            providers = {provider['id']: provider for provider in catalog['providers']}
            provider_ids = list(providers)
            default_index = provider_ids.index(catalog['default_provider'])
        except Exception:
            st.warning("暂时无法读取模型选项，可以继续使用知识搜索。")
            return

        provider_id = st.selectbox(
            "AI 服务商", provider_ids, index=default_index, key="ai_provider",
            format_func=lambda name: providers[name]['label'],
        )
        provider = providers[provider_id]
        st.caption(f"当前模型 · {provider['model']}")
        # DeepSeek 沿用当前会话的记录，其他服务商各自保留上下文。
        suffix = "" if provider_id == catalog['default_provider'] else f"_{provider_id}"
        history = st.session_state.setdefault(f"ai_chat_history{suffix}", [])
        history_sources = st.session_state.setdefault(f"ai_sources{suffix}", {})
        # ── 对话记录：可折叠（AI 回复后自动展开，可手动收起成一个小框）──
        if history:
            with st.expander("AI 对话记录", key="ai_expander", on_change="rerun"):
                # 内置滑动窗口：对话在固定高度内滚动，页面不会被撑高
                with st.container(height=360, border=True):
                    for idx, (role, content) in enumerate(history):
                        with st.chat_message(role):
                            st.markdown(content)
                            for number, source in enumerate(history_sources.get(idx, []), 1):
                                st.caption(f"[{number}] {source['id']} · {source['title']} · {source['source']}")

        # ── API Key + 推理程度 + 问题输入 ──
        saved_keys = st.session_state.setdefault("ai_provider_keys", {})
        with st.form("ai_question_form", border=False):
            api_key = st.text_input(
                f"{provider['label']} API Key",
                value=saved_keys.get(provider_id, ""),
                type="password",
                key=f"ai_api_key{suffix}",
                help=f"留空使用后端配置 {provider['api_key_env']}。",
            )
            reasoning_label = None
            if provider['supports_reasoning_effort']:
                reasoning_label = st.selectbox(
                    "推理程度",
                    list(REASONING_LEVELS),
                    index=1 if provider_id == catalog['default_provider'] else 0,
                    key=f"ai_reasoning{suffix}",
                )

            ai_q_col, ai_b_col = st.columns([5, 1])
            with ai_q_col:
                st.text_input(
                    "输入你的金融问题",
                    placeholder="例如：怎么开始理财？",
                    label_visibility="collapsed",
                    key="ai_question",
                )
            with ai_b_col:
                ai_send = st.form_submit_button(
                    "发送",
                    type="primary",
                    width="stretch",
                    on_click=_submit_question,
                )

        if ai_send and (ai_question := st.session_state.pop("ai_pending_question", "")):
            api_key = api_key.strip()
            saved_keys[provider_id] = api_key
            payload = {
                "message": ai_question,
                "provider": provider_id,
                "level": _user_level or "",
                "history": [{"role": role, "content": content[:8000]} for role, content in history[-12:]],
            }
            if reasoning_label is not None:
                payload["reasoning_effort"] = REASONING_LEVELS[reasoning_label]
            if api_key:
                payload["api_key"] = api_key

            history.append(("user", ai_question))
            sources = []
            try:
                reply = st.write_stream(httpx.stream_chat(f"{CHAT_API}/advice/stream", payload, sources))
            except Exception:
                reply = "AI 问答暂不可用，请检查连接或稍后重试。"
            history_sources[len(history)] = sources
            history.append(("assistant", reply))
            st.rerun()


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
    _render_ai_assistant()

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
            _show_knowledge(cards[0])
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
                _show_knowledge(topic, f"我想学习：{topic['title']}")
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
    _show_knowledge(data, user_input.strip())
    st.rerun()

for suggestion in st.session_state.get('kb_suggestions',[]):
    if st.button('学习：'+suggestion,key='suggest_'+suggestion):
        result=httpx.post(f'{LEARNING_API}/chat',json={'message':suggestion},timeout=10)
        if result.is_success:
            _show_knowledge(result.json())
            st.session_state.kb_suggestions=[];st.rerun()
results=st.session_state.get('kb_results',[])
if len(results)>1:
    selected=st.selectbox('其他相关知识',results,format_func=lambda r:r['title'])
    if st.button('阅读选中的知识'):
        _show_knowledge(selected)
        st.rerun()

try:
    response = httpx.get(f"{LEARNING_API}/progress", timeout=5)
    response.raise_for_status()
    progress = response.json()
except Exception:
    progress = None

learned_card_ids = {record["card_id"] for record in progress["records"]} if progress is not None else set()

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

        card_id = payload.get("id")
        if card_id in learned_card_ids:
            st.success("已学习")
        elif card_id and payload.get("difficulty") and st.button("标记已学", key=f"learned_{i}"):
            try:
                result = httpx.put(f"{LEARNING_API}/progress/{card_id}", timeout=5)
                result.raise_for_status()
            except Exception:
                st.error("学习记录保存失败，请重试")
            else:
                st.rerun()

        if theory_source:
            st.caption(f"理论出处：{theory_source}")
        from backend.modules.learning.topics import topic_tags
        from frontend.pathways import topic_links
        if card_id:
            for tag in topic_tags(title)[:2]:
                st.caption('继续学习：'+tag)
                topic_links(tag,f'knowledge_{i}_{tag}')

        if payload.get("prev_id") or payload.get("next_id"):
            previous, following = st.columns(2)
            for column, direction, label in ((previous, "prev", "上一节"), (following, "next", "下一节")):
                neighbor_id = payload.get(f"{direction}_id")
                neighbor_title = payload.get(f"{direction}_title") or neighbor_id
                if neighbor_id and column.button(f"{label}：{neighbor_title}", key=f"{direction}_card_{i}"):
                    _open_card(neighbor_id)

# ── 底部知识来源声明 ──
st.divider()
st.caption("知识来源：《个人理财》、《货币经济学》、《西方经济学》等经典教材")

with st.expander("我的学习记录"):
    if progress is None:
        st.caption("暂时无法加载学习记录")
    else:
        st.write(f"已学习 {progress['total']} 个知识点")
        for record in progress["records"]:
            card_id = record["card_id"]
            title = record.get("title") or card_id
            difficulty = record.get("difficulty") or "难度未知"
            if st.button(f"回看：{title}", key=f"review_card_{card_id}"):
                _open_card(card_id)
            st.caption(f"{difficulty} · {record['learned_at']}")
