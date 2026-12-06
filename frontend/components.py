"""
公共 UI 组件

- show_developing_placeholder: 旧的"开发中"占位页
- 用户定级系统：LEVEL_META、localStorage 桥接、@st.dialog 定级弹窗
"""

from __future__ import annotations

import streamlit as st
import httpx

from frontend.config import api_url
from frontend.assessment import init_state, submit, advance, should_finish

ASSESSMENT_API = api_url("assessment")
_LEVELS = ["L1", "L1.5", "L2", "L2.5", "L3"]
_LEVEL_VALUE = {"L1": 1.0, "L1.5": 1.5, "L2": 2.0, "L2.5": 2.5, "L3": 3.0}
_VALUE_LEVEL = {v: k for k, v in _LEVEL_VALUE.items()}
STORAGE_KEY = "welmate_user_level"
QUERY_KEY = "ul"

LEVEL_META = {
    "L1": {
        "label": "零基础",
        "desc": "刚开始接触理财，我们会从预算、储蓄、复利等基础概念开始。",
    },
    "L1.5": {
        "label": "入门预备",
        "desc": "知道一些基础概念，可以开始接触基金、债券等入门产品。",
    },
    "L2": {
        "label": "入门",
        "desc": "理解常见产品与风险收益，可以系统学习资产配置与基金选择。",
    },
    "L2.5": {
        "label": "进阶预备",
        "desc": "熟悉主流金融工具，可以接触组合理论、估值和宏观政策。",
    },
    "L3": {
        "label": "进阶",
        "desc": "具备较扎实的金融基础，适合衍生品、期权策略、货币政策传导等深入主题。",
    },
}


# ── 旧的占位页 ────────────────────────────────────────────

def show_developing_placeholder(module_name: str):
    """显示"开发中"占位页面"""
    st.set_page_config(
        page_title=f"{module_name} - 开发中",
        layout="centered"
    )

    # 占位卡片
    st.markdown(
        f"""
        <div style="
            text-align: center;
            padding: 80px 20px;
            background: var(--color-paper-2);
            border-radius: var(--radius-card);
            border: 2px dashed var(--color-rule);
            margin-top: 40px;
        ">
            <h1 style="font-size: 48px; margin-bottom: 8px;">开发中</h1>
            <h2 style="color: var(--color-ink-2); font-weight: 400;">{module_name} 模块</h2>
            <h3 style="color: var(--color-muted); font-weight: 400; margin-top: 0;">正在开发中，敬请期待</h3>
            <p style="color: var(--color-muted); font-size: 14px; margin-top: 32px;">
                预计将在下个版本上线
            </p>
        </div>
        """,
        unsafe_allow_html=True
    )


# ── 等级持久化：query_params + localStorage 桥接 ──────────

def read_persisted_level() -> str | None:
    """从 URL query param 读取已持久化的等级。

    query param 是 Python 端唯一的单一可信源：``persist_level`` 会同时写入
    query param（触发 rerun，Python 立即可见）和 localStorage（跨标签/重开浏览器保持）。

    注意：``st.query_params.get`` 在某些 Streamlit 版本下对单个值也会返回 list，
    这里统一展开为字符串后再校验。
    """
    v = st.query_params.get(QUERY_KEY)
    if isinstance(v, list):
        v = v[0] if v else None
    if isinstance(v, str) and v in _LEVEL_VALUE:
        return v
    return None


def get_user_level() -> str | None:
    """页面脚本读取当前用户等级的统一入口。

    优先读 ``st.session_state.user_level``（已在 ``app.py`` 启动时写入），
    回退到 ``read_persisted_level()`` 以保证页面切换/热重载等边界情况下仍能拿到等级。
    不会触发弹窗；弹窗只由 ``app.py`` 在等级完全缺失时负责弹出。
    """
    v = st.session_state.get("user_level")
    if isinstance(v, str) and v in _LEVEL_VALUE:
        return v
    return read_persisted_level()


def persist_level(level: str) -> None:
    if level not in _LEVEL_VALUE:
        raise ValueError(f"invalid level: {level}")
    st.session_state.browser_command = {"action":"set", "value":level}
    st.session_state.user_level = level
    st.query_params[QUERY_KEY] = level


def hydrate_level_from_localstorage() -> None:
    level = st.session_state.get("browser_level")
    if level in _LEVEL_VALUE and not st.query_params.get(QUERY_KEY):
        st.session_state.user_level = level
        st.query_params[QUERY_KEY] = level


def sync_level_to_localstorage(level: str) -> None:
    if level in _LEVEL_VALUE:
        st.session_state.browser_command = {"action":"set", "value":level}


# ── 定级弹窗 ─────────────────────────────────────────────

def _init_assessment_state() -> None:
    init_state(st.session_state)


def _fetch_question(level_label: str) -> dict | None:
    """从后端抽题；失败返回 None 并把错误塞到 session_state。"""
    try:
        r = httpx.get(
            f"{ASSESSMENT_API}/question",
            params={
                "difficulty": level_label,
                "exclude": ",".join(st.session_state.assess_used_ids),
            },
            timeout=10.0,
        )
        r.raise_for_status()
        st.session_state.assess_loading_error = None
        return r.json()
    except Exception as e:  # noqa: BLE001
        st.session_state.assess_loading_error = str(e)
        return None


def _grade_answer(qid: str, answer_letter: str) -> dict | None:
    try:
        r = httpx.post(
            f"{ASSESSMENT_API}/grade",
            json={"id": qid, "answer": answer_letter},
            timeout=10.0,
        )
        r.raise_for_status()
        st.session_state.assess_loading_error = None
        return r.json()
    except Exception as e:  # noqa: BLE001
        st.session_state.assess_loading_error = str(e)
        return None


def _next_level_label() -> str:
    return _VALUE_LEVEL[st.session_state.assess_current_level]


def _start_assessment() -> None:
    _init_assessment_state()
    s = st.session_state
    s.assess_started = True
    s.assess_current_question = _fetch_question("L2")


def _submit_current(given_letter: str) -> None:
    """判当前题：更新等级/连对连错，把反馈存起来，但不切下一题。

    成功判分时计数并排除已答题；重复提交不改变状态。
    """
    submit(st.session_state, given_letter, _grade_answer)


def _advance_to_next() -> None:
    advance(st.session_state, _fetch_question)


def _retry_assessment() -> None:
    s = st.session_state
    if s.assess_current_question is None:
        s.assess_current_question = _fetch_question(_next_level_label())
    else:
        s.assess_loading_error = None


def _dismiss_assessment() -> None:
    for key in list(st.session_state.keys()):
        if key.startswith("assess_"):
            del st.session_state[key]
    st.session_state.assess_intro_seen = True


def _request_retest() -> None:
    _dismiss_assessment()
    st.session_state.assess_retest_requested = True


@st.dialog("理财学习定级", dismissible=False)
def level_assessment_dialog() -> None:
    """显示首次定级或重新测试弹窗。"""
    _init_assessment_state()
    s = st.session_state

    if not s.assess_started:
        _render_intro()
        return

    # 先展示加载/提交错误，避免 loading_error 与 finished 同时存在时
    # 错误被结果页掩盖（例如旧版本中加载失败会直接 finished）。
    if s.assess_loading_error:
        st.error(f"题目加载/提交失败：{s.assess_loading_error}")
        st.button("重试", type="primary", use_container_width=True, on_click=_retry_assessment)
    elif s.assess_finished:
        _render_result()
    else:
        _render_question()

    if st.button("退出测试", type="tertiary", width="stretch"):
        _dismiss_assessment()
        st.rerun()


def _render_intro() -> None:
    # 只要引导页渲染过，本次会话内就不要再因为页面切换而反复自动弹出。
    st.session_state.assess_intro_seen = True

    st.write("约 5 至 8 道选择题，难度随作答调整。完成后会按学习等级推荐内容。")
    st.button(
        "开始测试",
        type="primary",
        use_container_width=True,
        on_click=_start_assessment,
    )
    if st.button("暂不测试，先随便看看", type="tertiary", use_container_width=True):
        _dismiss_assessment()
        st.rerun()
    st.caption("随时可以在页面顶部重新测试；等级只保存在你自己的浏览器里。")


def _render_question() -> None:
    s = st.session_state
    q = s.assess_current_question
    if q is None:
        return

    st.caption(
        f"第 {s.assess_question_count if s.assess_awaiting_next else s.assess_question_count + 1} 题（共约 5 至 8 题）"
        f" · 当前难度 {q['difficulty']}"
    )
    st.markdown(f"### {q['stem']}")

    options = q["options"]
    label_to_letter = {f"{o['letter']}) {o['text']}": o["letter"] for o in options}

    disabled = s.assess_awaiting_next
    chosen_label = st.radio(
        "请选择一个答案",
        options=list(label_to_letter.keys()),
        index=None,
        label_visibility="collapsed",
        key=f"assess_option_{q['id']}",
        disabled=disabled,
    )

    fb = s.assess_current_feedback
    if not s.assess_awaiting_next:
        st.button(
            "提交答案",
            type="primary",
            use_container_width=True,
            disabled=chosen_label is None,
            on_click=_submit_current,
            args=(label_to_letter.get(chosen_label, ""),),
        )
    else:
        if fb is not None:
            if fb["correct"]:
                st.success(f"回答正确（{fb['given']}）")
            else:
                st.error(
                    f"你的选择是 {fb['given']}，参考答案是 {fb['correct_letter']}。"
                )
            if fb["explanation"]:
                st.write(f"**解析**　{fb['explanation']}")

        last_question = should_finish(s)
        st.button(
            "查看结果" if last_question else "下一题",
            type="primary",
            use_container_width=True,
            on_click=_advance_to_next,
        )


def _render_result() -> None:
    s = st.session_state
    level = _VALUE_LEVEL[s.assess_current_level]
    meta = LEVEL_META[level]
    total = s.assess_question_count
    correct = s.assess_correct_count

    with st.container(border=True, key="assessment_result"):
        st.header(f"{level} · {meta['label']}", anchor=False)
        st.caption(f"共 {total} 题，答对 {correct} 题")
        st.write(f"说明：你当前的学习水平大致为「{meta['label']}」——{meta['desc']}")

    if st.button("开始学习", type="primary", use_container_width=True):
        persist_level(level)
        _dismiss_assessment()
        st.rerun()

    st.caption("结果只用于内容推荐；可在页面顶部随时重新测试。")


def render_assessment_entry() -> None:
    """让跳过引导的用户随时开始定级。"""
    if st.button("开始定级测试", key="header_start_assessment", type="tertiary"):
        st.session_state.assess_intro_seen = False
        st.session_state.assess_retest_requested = True
        st.rerun()


def render_level_menu(level: str) -> None:
    """在顶部显示学习等级和重新测试入口。"""
    meta = LEVEL_META[level]
    with st.popover(f"{level} · {meta['label']}", type="tertiary"):
        st.caption("学习等级")
        st.button("重新测试", type="tertiary", on_click=_request_retest)
