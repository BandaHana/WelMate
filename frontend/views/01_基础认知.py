"""模块1: 基础理财认知 - 半引导式AI知识学习 + AI 智能问答"""

import sys
from base64 import b64encode
from pathlib import Path

import streamlit as st
from backend.modules.learning.topics import topic_tags
from frontend import api_client as httpx
from frontend.pathways import topic_links

sys.path.insert(0, str(Path(__file__).parent.parent))
from components import get_user_level  # noqa: E402

from frontend.config import api_url
LEARNING_API = api_url("learning")
CHAT_API = api_url("chat")
REASONING_LEVELS = {"低": "low", "高": "high", "最高": "max"}
PROVIDER_LOGO_DIR = Path(__file__).resolve().parents[1] / "assets" / "ai-providers"

_user_level = get_user_level()


def _remember_card(data):
    if data.get("difficulty") and data.get("id"):
        st.session_state.last_read_card = {
            "card_id": data["id"], "title": data["title"],
            "module_theme": data.get("module_theme"), "difficulty": data["difficulty"],
        }


def _show_knowledge(data, user_message=None):
    for key in list(st.session_state.keys()):
        if key.startswith("quiz_visible_reader_"):
            del st.session_state[key]
    history = [("user", user_message)] if user_message else []
    st.session_state.chat_history = history + [("assistant", data)]
    _remember_card(data)


def _toggle_recommendation(topic, expander_key):
    origin_id = topic["id"]
    st.session_state.recommended_chapters.pop(origin_id, None)
    st.session_state.pop(f"quiz_visible_recommend_{origin_id}", None)
    if st.session_state[expander_key]:
        _remember_card(topic)


def _open_card(card_id, *, close_chat=False, origin_id=None):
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
    if origin_id is None:
        _show_knowledge(data)
    else:
        st.session_state.recommended_chapters[origin_id] = data
        st.session_state.pop(f"quiz_visible_recommend_{origin_id}", None)
        _remember_card(data)
    if close_chat:
        st.session_state.ai_enabled = False
    st.rerun()


def _render_ai_sources(sources, message_key):
    if not sources:
        st.caption("未引用本地知识库资料")
        return
    with st.expander(f"查看来源（{len(sources)}）", type="compact"):
        for number, source in enumerate(sources, 1):
            title = source['title'] or source['id']
            st.caption(f"[{number}] {title} · {source['source']}")
            if source.get('kind') == 'knowledge_card' and st.button(
                f"阅读：{title}", key=f"ai_source_{message_key}_{number}", type="tertiary",
            ):
                _open_card(source['id'], close_chat=True)


def _render_ai_assistant():
    def _submit_question():
        question = st.session_state.ai_question.strip()
        st.session_state.ai_pending_question = question
        st.session_state.ai_question = ""
        if question:
            st.session_state.pop("ai_check_key", None)

    def _remind_key_check():
        st.session_state.ai_check_key = True

    st.subheader("AI 智能问答")
    try:
        catalog = httpx.cached_get_json(f"{CHAT_API}/providers", timeout=5)
        providers = {provider['id']: provider for provider in catalog['providers']}
        provider_ids = list(providers)
        default_index = provider_ids.index(catalog['default_provider'])
    except Exception:
        st.warning("暂时无法读取模型选项，可以继续使用上方的知识搜索。")
        return

    active_model = st.empty()
    with st.expander("模型设置", key="ai_model_settings"):
        provider_icons = {
            path.stem: f"![](data:image/svg+xml;base64,{b64encode(path.read_bytes()).decode('ascii')})"
            for path in PROVIDER_LOGO_DIR.glob("*.svg")
        }
        with st.container(key="ai_provider_cards", border=True):
            provider_id = st.radio(
                "AI 服务商", provider_ids, index=default_index, key="ai_provider",
                format_func=lambda name: f"{provider_icons.get(name, '')} {providers[name]['label']}".lstrip(),
                horizontal=True, on_change=_remind_key_check, width="stretch",
            )
        provider = providers[provider_id]
        models = {model['id']: model for model in provider.get('models', ())}
        if not models:
            models = {provider['model']: provider}
        model_ids = list(models)

        # DeepSeek 沿用当前会话的记录，其他服务商各自保留上下文。
        suffix = "" if provider_id == catalog['default_provider'] else f"_{provider_id}"
        selected_models = st.session_state.setdefault("ai_selected_models", {})
        previous_model = selected_models.get(provider_id)
        saved_keys = st.session_state.setdefault("ai_provider_keys", {})
        with st.container(key="ai_model_cards", border=True):
            model_id = st.radio(
                "AI 模型", model_ids, index=model_ids.index(previous_model) if previous_model in models else 0,
                key=f"ai_model_{provider_id}", horizontal=True, on_change=_remind_key_check, width="stretch",
            )
        selected_models[provider_id] = model_id
        api_key = st.text_input(
            f"{provider['label']} API Key",
            value=saved_keys.get(provider_id, ""),
            type="password",
            placeholder="留空使用后端配置",
            key=f"ai_api_key{suffix}",
            help=f"使用后端配置 {provider['api_key_env']} 时可留空。同一服务商的 Key 可用于已授权的模型。",
        )
        if st.session_state.get("ai_check_key"):
            st.info(f"已切换到 {model_id}。请确认 {provider['label']} API Key 有权访问该模型，需要时可在此更换。")
        saved_keys[provider_id] = api_key

        reasoning_label = None
        if models[model_id]['supports_reasoning_effort']:
            reasoning_label = st.selectbox(
                "推理程度",
                list(REASONING_LEVELS),
                index=1 if provider_id == catalog['default_provider'] else 0,
                key=f"ai_reasoning{suffix}",
            )
    active_model.caption(f"{provider['label']} · {model_id}")

    history = st.session_state.setdefault(f"ai_chat_history{suffix}", [])
    history_sources = st.session_state.setdefault(f"ai_sources{suffix}", {})
    transcript = st.container(height=360, border=True, key="ai_transcript", autoscroll=True)
    with transcript:
        empty_history = st.empty()
        if not history:
            empty_history.caption("还没有对话。输入你的理财问题开始。")
        for idx, (role, content) in enumerate(history):
            with st.chat_message(role):
                st.markdown(content)
                if role == "assistant":
                    _render_ai_sources(history_sources.get(idx, []), f"{suffix}_{idx}")

    with st.form("ai_question_form", border=False):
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
        payload = {
            "message": ai_question,
            "provider": provider_id,
            "model": model_id,
            "level": _user_level or "",
            "history": [{"role": role, "content": content[:8000]} for role, content in history[-12:]],
        }
        if reasoning_label is not None:
            payload["reasoning_effort"] = REASONING_LEVELS[reasoning_label]
        if api_key:
            payload["api_key"] = api_key

        empty_history.empty()
        sources = []
        with transcript:
            with st.chat_message("user"):
                st.markdown(ai_question)
            with st.chat_message("assistant"):
                try:
                    reply = st.write_stream(httpx.stream_chat(f"{CHAT_API}/advice/stream", payload, sources))
                except Exception:
                    reply = "AI 问答暂不可用，请检查连接或稍后重试。"
                    st.markdown(reply)
                _render_ai_sources(sources, f"{suffix}_{len(history) + 1}")
        history.append(("user", ai_question))
        history_sources[len(history)] = sources
        history.append(("assistant", reply))


with st.container(key="learning_header", horizontal=True, vertical_alignment="center", horizontal_alignment="distribute"):
    st.title("基础理财认知", anchor=False, width="content")
    ai_enabled = st.session_state.get("ai_enabled", False)
    if st.button(
        "收起问答" if ai_enabled else "AI 智能问答",
        key="ai_toggle", type="secondary" if ai_enabled else "primary",
    ):
        st.session_state.ai_enabled = not ai_enabled
        st.rerun()

# ── 初始化会话状态 ──
if "chat_history" not in st.session_state:
    st.session_state.chat_history = []  # 页面最下方最多保留一次问答记录 [(role, content), ...]

# ── 知识库检索对话框 ──
with st.container(key="knowledge_search"), st.form("kb_search_form", border=False):
    chat_col, btn_col = st.columns([5, 1.25], gap="small", vertical_alignment="bottom")
    user_input = chat_col.text_input("输入你感兴趣的理财知识点", placeholder="例如：复利、资产配置、基金定投……")
    send = btn_col.form_submit_button("搜索知识", type="primary", width="stretch")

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

if ai_enabled:
    with st.container(key="ai_workspace"):
        _render_ai_assistant()

# ── 获取推荐选项（存 session_state，只有点「换一批」才刷新） ──
def _fetch_recommend():
    try:
        topics = httpx.cached_get_json(
            f"{LEARNING_API}/recommend",
            learner_id=st.session_state.learner_id,
            params={
                "count": 3,
                "level": _user_level or "",
                "theme": st.session_state.get("learning_theme", "全部").replace("全部", ""),
                "exclude": ",".join(st.session_state.get("shown_topic_ids", [])),
            },
            timeout=5,
        )["topics"]
        st.session_state.shown_topic_ids = (st.session_state.get("shown_topic_ids", []) + [t["id"] for t in topics])[-100:]
        return topics
    except Exception:
        return []

try:
    themes = httpx.cached_get_json(f"{LEARNING_API}/themes", timeout=5)["themes"]
except Exception:
    themes = []
_review = st.session_state.pop('review_theme', None)
if _review in themes:
    st.session_state.learning_theme = _review
if _review:
    try:
        related = httpx.get(f'{LEARNING_API}/related',params={'theme':_review,'level':_user_level or ''},timeout=5)
        related.raise_for_status()
        cards = related.json()['cards']
        if cards:
            _show_knowledge(cards[0])
    except Exception:
        st.warning('相关知识暂时无法加载，可用主题筛选或关键词继续学习。')

try:
    progress = httpx.cached_get_json(
        f"{LEARNING_API}/progress",
        learner_id=st.session_state.learner_id,
        rev=st.session_state.get("progress_rev", 0),
        timeout=5,
    )
except Exception:
    progress = None

learned_card_ids = {record["card_id"] for record in progress["records"]} if progress is not None else set()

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

def _render_knowledge_card(payload, learned_ids, *, scope, origin_id=None):
    if not isinstance(payload, dict):
        st.markdown(str(payload))
        return

    title = payload.get("title", "")
    content = payload.get("content", "")
    quiz_answer = payload.get("quiz_answer", "")
    quiz_explanation = payload.get("quiz_explanation", "")
    theory_source = payload.get("theory_source", "")

    card_id = payload.get("id")
    if title and (origin_id is None or card_id != origin_id):
        st.markdown(f"## {title}")
    metadata = " · ".join(value for value in (payload.get("module_theme"), payload.get("difficulty")) if value)
    if metadata:
        st.caption(metadata)
    if content:
        st.markdown(content)

    if quiz_answer:
        visible_key = f"quiz_visible_{scope}"
        if visible_key not in st.session_state:
            st.session_state[visible_key] = False

        toggle_label = "隐藏答案和解析" if st.session_state[visible_key] else "显示答案和解析"
        if st.button(toggle_label, key=f"quiz_toggle_{scope}"):
            st.session_state[visible_key] = not st.session_state[visible_key]
            st.rerun()

        if st.session_state[visible_key]:
            st.markdown(f"**答案：** {quiz_answer}")
            if quiz_explanation:
                st.markdown(f"**解析：** {quiz_explanation}")

    if card_id in learned_ids:
        st.success("已学习")
    elif card_id and payload.get("difficulty") and st.button("标记已学", key=f"learned_{scope}"):
        try:
            result = httpx.put(f"{LEARNING_API}/progress/{card_id}", timeout=5)
            result.raise_for_status()
        except Exception:
            st.error("学习记录保存失败，请重试")
        else:
            st.session_state.progress_rev = st.session_state.get("progress_rev", 0) + 1
            st.rerun()

    if theory_source:
        st.caption(f"理论出处：{theory_source}")
    if payload.get("prev_id") or payload.get("next_id"):
        previous, following = st.columns(2)
        for column, direction, label in ((previous, "prev", "上一节"), (following, "next", "下一节")):
            neighbor_id = payload.get(f"{direction}_id")
            neighbor_title = payload.get(f"{direction}_title") or neighbor_id
            if neighbor_id and column.button(f"{label}：{neighbor_title}", key=f"{direction}_card_{scope}"):
                _open_card(neighbor_id, origin_id=origin_id)

    related_topics = topic_tags(title)[:2] if card_id else []
    if related_topics:
        with st.expander("按主题延伸学习", type="compact"):
            for tag in related_topics:
                st.caption(tag)
                topic_links(tag, f"knowledge_{scope}_{tag}")

# ── 知识阅读 ──
for i, (role, payload) in enumerate(st.session_state.chat_history):
    if role == "user":
        st.caption(payload)
        continue

    card_id = payload.get("id", "") if isinstance(payload, dict) else ""
    with st.container(key=f"knowledge_reader_{i}_{card_id}", border=True):
        _render_knowledge_card(payload, learned_card_ids, scope=f"reader_{i}")

with st.container(key="learning_workspace"):
    with st.container(key="learning_recommendations"):
        with st.container(key="recommend_controls"):
            st.subheader("推荐学习")
            with st.container(horizontal=True, vertical_alignment="bottom"):
                st.selectbox("学习主题", ["全部"] + themes, key="learning_theme", width=240)
                refresh_requested = st.button("换一批", type="tertiary")
        _signature = (_user_level, st.session_state.learning_theme)
        theme_changed = st.session_state.get("recommend_signature") != _signature
        if theme_changed:
            st.session_state.shown_topic_ids = []
            st.session_state.recommend_signature = _signature

        st.session_state.setdefault("recommended_chapters", {})
        if theme_changed or refresh_requested or not st.session_state.get("recommend_topics"):
            for topic in st.session_state.get("recommend_topics", []):
                st.session_state[f"recommendation_{topic['id']}"] = False
                st.session_state.pop(f"quiz_visible_recommend_{topic['id']}", None)
            st.session_state.recommended_chapters.clear()
            with st.spinner("正在为你推荐学习话题……"):
                st.session_state.recommend_topics = _fetch_recommend()

        recommend_topics = st.session_state.recommend_topics
        if not recommend_topics:
            st.info("当前主题暂无推荐内容，可调整主题或搜索知识点。")
        else:
            with st.container(key="recommend_cards", gap=None):
                for topic in recommend_topics:
                    origin_id = topic["id"]
                    expander_key = f"recommendation_{origin_id}"
                    summary = (topic.get("summary") or "").split("。", 1)[0]
                    preview = summary[:54] + ("…" if len(summary) > 54 else "。") if summary else ""
                    metadata = " / ".join(value for value in (topic.get("module_theme"), topic.get("difficulty")) if value)
                    label = f"**{topic['title']}**" + "".join(f"  \n{text}" for text in (metadata, preview) if text)
                    panel = st.expander(label, key=expander_key, on_change=_toggle_recommendation, args=(topic, expander_key))
                    if panel.open:
                        card = st.session_state.recommended_chapters.get(origin_id, topic)
                        with panel, st.container(key=f"knowledge_reader_recommend_{origin_id}_{card['id']}"):
                            _render_knowledge_card(card, learned_card_ids, scope=f"recommend_{origin_id}", origin_id=origin_id)

    with st.container(key="reading_history"):
        last_read = st.session_state.get("last_read_card")
        if not last_read and progress:
            last_read = next((record for record in progress["records"] if record.get("title")), None)
        if last_read:
            with st.container(key="continue_learning", border=True):
                st.caption("上次阅读" if st.session_state.get("last_read_card") else "最近已学")
                st.markdown(f"**{last_read['title']}**")
                metadata = " / ".join(value for value in (last_read.get("module_theme"), last_read.get("difficulty")) if value)
                if metadata:
                    st.caption(metadata)
                if st.button("继续学习", key="resume_knowledge_card"):
                    _open_card(last_read["card_id"])

        with st.expander("我的学习记录", expanded=True):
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

# ── 底部知识来源声明 ──
st.divider()
st.caption("知识来源：《个人理财》、《货币经济学》、《西方经济学》等经典教材")
