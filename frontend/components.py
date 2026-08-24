"""
公共 UI 组件

- show_developing_placeholder: 旧的"开发中"占位页
- 用户定级系统：LEVEL_META、localStorage 桥接、@st.dialog 定级弹窗
"""

from __future__ import annotations

import streamlit as st
import streamlit.components.v1 as components
import httpx

ASSESSMENT_API = "http://localhost:8000/api/v1/assessment"
_LEVELS = ["L1", "L1.5", "L2", "L2.5", "L3"]
_LEVEL_VALUE = {"L1": 1.0, "L1.5": 1.5, "L2": 2.0, "L2.5": 2.5, "L3": 3.0}
_VALUE_LEVEL = {v: k for k, v in _LEVEL_VALUE.items()}
STORAGE_KEY = "welmate_user_level"
QUERY_KEY = "ul"

LEVEL_META = {
    "L1": {
        "label": "零基础",
        "emoji": "🌱",
        "desc": "刚开始接触理财，我们会从预算、储蓄、复利等基础概念开始。",
        "color": "#2e7d32",
    },
    "L1.5": {
        "label": "入门预备",
        "emoji": "🌿",
        "desc": "知道一些基础概念，可以开始接触基金、债券等入门产品。",
        "color": "#558b2f",
    },
    "L2": {
        "label": "入门",
        "emoji": "📘",
        "desc": "理解常见产品与风险收益，可以系统学习资产配置与基金选择。",
        "color": "#1565c0",
    },
    "L2.5": {
        "label": "进阶预备",
        "emoji": "📗",
        "desc": "熟悉主流金融工具，可以接触组合理论、估值和宏观政策。",
        "color": "#6a1b9a",
    },
    "L3": {
        "label": "进阶",
        "emoji": "🎓",
        "desc": "具备较扎实的金融基础，适合衍生品、期权策略、货币政策传导等深入主题。",
        "color": "#c62828",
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
            background: #f8f9fa;
            border-radius: 16px;
            border: 2px dashed #d0d0d0;
            margin-top: 40px;
        ">
            <h1 style="font-size: 48px; margin-bottom: 8px;">开发中</h1>
            <h2 style="color: #555; font-weight: 400;">{module_name} 模块</h2>
            <h3 style="color: #888; font-weight: 300; margin-top: 0;">正在开发中，敬请期待</h3>
            <p style="color: #aaa; font-size: 14px; margin-top: 32px;">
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
    """把等级写入 query param（立即生效）+ localStorage（跨会话保持）。"""
    if level not in _LEVEL_VALUE:
        raise ValueError(f"invalid level: {level}")
    st.query_params[QUERY_KEY] = level
    _write_localstorage(STORAGE_KEY, level)


def clear_persisted_level() -> None:
    """清除等级（用于"重新测试"按钮）。"""
    # 先写 localStorage（同步 removeItem），再清 query param 触发 rerun
    _clear_localstorage(STORAGE_KEY)
    # query_params.pop 会触发 rerun
    st.query_params.pop(QUERY_KEY, None)


def _write_localstorage(key: str, value: str) -> None:
    """在浏览器父窗口写 localStorage（0 高度 iframe，不可见）。"""
    html = f"""
    <script>
      try {{
        window.parent.localStorage.setItem({key!r}, {value!r});
      }} catch (e) {{}}
    </script>
    """
    components.html(html, height=0)


def _clear_localstorage(key: str) -> None:
    html = f"""
    <script>
      try {{
        window.parent.localStorage.removeItem({key!r});
      }} catch (e) {{}}
    </script>
    """
    components.html(html, height=0)


def hydrate_level_from_localstorage() -> None:
    """应用启动时调用一次：若 query param 没有等级但 localStorage 有，
    则把 localStorage 的值补到 URL 上并整页重载一次，让 Python 端读到。"""
    if st.query_params.get(QUERY_KEY):
        return
    html = f"""
    <script>
      (function() {{
        try {{
          var v = window.parent.localStorage.getItem({STORAGE_KEY!r});
          if (v) {{
            var u = new URL(window.parent.location.href);
            u.searchParams.set({QUERY_KEY!r}, v);
            window.parent.location.href = u.toString();
          }}
        }} catch (e) {{}}
      }})();
    </script>
    """
    components.html(html, height=0)


def sync_level_to_localstorage(level: str) -> None:
    """等级已在 URL 中（刷新/外链场景）时，把它幂等写回 localStorage。

    与 persist_level 的区别：不改 query param、不触发 rerun。"""
    if level not in _LEVEL_VALUE:
        return
    html = f"""
    <script>
      (function() {{
        try {{
          if (window.parent.localStorage.getItem({STORAGE_KEY!r}) !== {level!r}) {{
            window.parent.localStorage.setItem({STORAGE_KEY!r}, {level!r});
          }}
        }} catch (e) {{}}
      }})();
    </script>
    """
    components.html(html, height=0)


# ── 定级弹窗 ─────────────────────────────────────────────

def _init_assessment_state() -> None:
    s = st.session_state
    s.setdefault("assess_started", False)
    s.setdefault("assess_finished", False)
    s.setdefault("assess_intro_seen", False)    # 本次会话是否已展示过测试引导
    s.setdefault("assess_current_level", 2.0)   # 起始 L2
    s.setdefault("assess_streak_at_top", 0)     # L3 连对
    s.setdefault("assess_streak_at_bottom", 0)  # L1 连错
    s.setdefault("assess_question_count", 0)
    s.setdefault("assess_correct_count", 0)
    s.setdefault("assess_used_ids", [])
    s.setdefault("assess_current_question", None)
    s.setdefault("assess_current_feedback", None)  # 本题提交后的反馈
    s.setdefault("assess_awaiting_next", False)    # 本题已判分、等"下一题"
    s.setdefault("assess_loading_error", None)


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

    注意：这里不增加 assess_question_count。题号只在用户点击"下一题"时 +1；
    如果用户点击"查看结果"，则当前题会被 _advance_to_next 计入总数。
    """
    s = st.session_state
    q = s.assess_current_question
    if q is None or s.assess_awaiting_next:
        return

    grade = _grade_answer(q["id"], given_letter)
    if grade is None:
        return  # _grade_answer 已写错误信息

    if grade["correct"]:
        s.assess_correct_count += 1
    s.assess_current_feedback = {
        "given": given_letter,
        "correct": grade["correct"],
        "correct_letter": grade["correct_letter"],
        "explanation": grade["explanation"],
    }

    level = s.assess_current_level
    level = min(3.0, level + 0.5) if grade["correct"] else max(1.0, level - 0.5)
    s.assess_current_level = level

    if level == 3.0 and grade["correct"]:
        s.assess_streak_at_top += 1
    else:
        s.assess_streak_at_top = 0
    if level == 1.0 and not grade["correct"]:
        s.assess_streak_at_bottom += 1
    else:
        s.assess_streak_at_bottom = 0

    s.assess_awaiting_next = True


def _advance_to_next() -> None:
    """从"已判分"状态切到下一题，或在满足终止条件时进入结果页。

    只有这个入口会增加题号（assess_question_count）：
    - 点击"下一题"：当前题计入已答数量，然后加载下一题；
    - 点击"查看结果"：当前题计入已答数量，立即结束，不再抽下一题。
    """
    s = st.session_state
    # 把当前题加入 used（在此刻而非提交时，避免同题被下一轮抽回）
    if s.assess_current_question:
        s.assess_used_ids.append(s.assess_current_question["id"])
    s.assess_current_feedback = None
    s.assess_awaiting_next = False

    # 当前题号 = 已完成题数 + 1。点击"下一题/查看结果"时，当前题已完成。
    current_number = s.assess_question_count + 1
    s.assess_question_count = current_number

    level = s.assess_current_level
    # 至少答 5 题才允许触顶/触底提前终止，避免 L2 连对 3 题就过早定到 L3
    reached_min = current_number >= 5
    at_top = level == 3.0 and s.assess_streak_at_top >= 2
    at_bottom = level == 1.0 and s.assess_streak_at_bottom >= 2
    hit_cap = current_number >= 8
    if hit_cap or (reached_min and (at_top or at_bottom)):
        s.assess_finished = True
        s.assess_current_question = None
        return

    q = _fetch_question(_VALUE_LEVEL[level])
    if q is None:
        # 题目加载失败时保留测试进度，由上层展示错误和"重试"，
        # 不要直接进入结果页，否则用户会被误判成当前等级。
        return
    s.assess_current_question = q


@st.dialog("欢迎来到 WelMate 财伴", width="large")
def level_assessment_dialog() -> None:
    """首次进入网站时的定级测试弹窗。调用方：若 read_persisted_level() 为 None 则调用。"""
    _init_assessment_state()
    s = st.session_state

    if not s.assess_started:
        _render_intro()
        return

    # 先展示加载/提交错误，避免 loading_error 与 finished 同时存在时
    # 错误被结果页掩盖（例如旧版本中加载失败会直接 finished）。
    if s.assess_loading_error:
        st.error(f"题目加载/提交失败：{s.assess_loading_error}")
        if st.button("重试", type="primary", use_container_width=True):
            if s.assess_current_question is None:
                # 题目加载失败：重新抽一道当前难度的题
                s.assess_current_question = _fetch_question(_next_level_label())
            else:
                # 提交判分失败：保留当前题，清错后让用户重新提交
                s.assess_loading_error = None
            st.rerun()
        return

    if s.assess_finished:
        _render_result()
        return

    _render_question()


def _render_intro() -> None:
    # 只要引导页渲染过，本次会话内就不要再因为页面切换而反复自动弹出。
    st.session_state.assess_intro_seen = True

    st.markdown(
        """
        <div style="text-align:center; padding: 8px 0 4px;">
          <div style="font-size: 48px;">💰</div>
          <h2 style="margin: 8px 0;">先花 1 分钟测一下你的理财起点</h2>
          <p style="color:#666;">
            我们会根据答题情况把你定位在
            <b>L1 零基础</b> ～ <b>L3 进阶</b> 之间，
            然后为你推荐合适的内容。<br/>
            共约 6–8 道选择题，题目会根据你的回答自适应调整难度。
          </p>
        </div>
        """,
        unsafe_allow_html=True,
    )
    st.button(
        "开始测试",
        type="primary",
        use_container_width=True,
        on_click=_start_assessment,
    )
    if st.button("暂不测试，先随便看看", use_container_width=True):
        # 本次会话不再自动弹出；之后可从侧边栏进入测试。
        st.rerun()
    st.caption("随时可以在侧边栏重新测试；等级只保存在你自己的浏览器里。")


def _render_question() -> None:
    s = st.session_state
    q = s.assess_current_question
    if q is None:
        return

    st.caption(
        f"第 {s.assess_question_count + 1} 题（共约 6–8 题）"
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
        if st.button(
            "提交答案",
            type="primary",
            use_container_width=True,
            disabled=chosen_label is None,
        ):
            _submit_current(label_to_letter[chosen_label])
            st.rerun()
    else:
        if fb is not None:
            if fb["correct"]:
                st.success(f"✅ 答对了（{fb['given']}）")
            else:
                st.error(
                    f"❌ 答错了。你选了 {fb['given']}，"
                    f"正确答案是 {fb['correct_letter']}"
                )
            if fb["explanation"]:
                st.info(f"💡 {fb['explanation']}")

        at_top = (
            s.assess_current_level == 3.0 and s.assess_streak_at_top >= 2
        )
        at_bottom = (
            s.assess_current_level == 1.0 and s.assess_streak_at_bottom >= 2
        )
        # 必须与 _advance_to_next 的终止条件保持一致：
        # 当前题号 = 已完成题数 + 1；答满 8 题，或至少答 5 题后触顶/触底。
        current_number = s.assess_question_count + 1
        reached_min = current_number >= 5
        last_question = (
            (reached_min and (at_top or at_bottom))
            or current_number >= 8
        )
        if st.button(
            "查看结果" if last_question else "下一题",
            type="primary",
            use_container_width=True,
        ):
            _advance_to_next()
            st.rerun()


def _render_result() -> None:
    s = st.session_state
    level = _VALUE_LEVEL[s.assess_current_level]
    meta = LEVEL_META[level]
    total = s.assess_question_count
    correct = s.assess_correct_count

    st.markdown(
        f"""
        <div style="text-align:center; padding: 16px 0 8px;">
          <div style="font-size: 56px;">{meta['emoji']}</div>
          <div style="font-size: 12px; color:#888; letter-spacing: 2px;">YOUR LEVEL</div>
          <h1 style="margin: 4px 0; color:{meta['color']};">{level} · {meta['label']}</h1>
          <p style="color:#555; max-width: 520px; margin: 8px auto;">{meta['desc']}</p>
          <p style="color:#999; font-size:13px;">共 {total} 题，答对 {correct} 题。</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    if st.button("开始学习 🚀", type="primary", use_container_width=True):
        persist_level(level)
        for k in list(s.keys()):
            if k.startswith("assess_"):
                del s[k]
        st.session_state.user_level = level
        st.rerun()

    st.caption("结果只用于内容推荐；可在侧边栏随时重新测试。")


def render_sidebar_assessment_entry() -> None:
    """未定级用户在跳过引导后的侧边栏测试入口。"""
    st.sidebar.markdown(
        """
        <div style="
            border:1px solid rgba(128,128,128,0.25);
            border-radius:12px;
            padding:10px 12px;
            margin: 4px 0 12px;
            background: rgba(127,127,127,0.05);
        ">
          <div style="font-size:12px; color:#888;">尚未定级</div>
          <div style="font-size:14px; color:#444; margin-top:2px;">
            完成 1 分钟小测试，获得更适合你的内容推荐。
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    if st.sidebar.button("开始定级测试", type="primary", use_container_width=True):
        st.session_state.assess_intro_seen = False
        st.rerun()


def render_sidebar_level_card() -> None:
    """侧边栏品牌块下方的当前等级卡 + "重新测试"入口。"""
    level = st.session_state.get("user_level") or read_persisted_level()
    if not level:
        return
    meta = LEVEL_META.get(level, LEVEL_META["L2"])
    st.sidebar.markdown(
        f"""
        <div style="
            border:1px solid rgba(128,128,128,0.25);
            border-radius:12px;
            padding:10px 12px;
            margin: 4px 0 12px;
            background: rgba(127,127,127,0.05);
        ">
          <div style="font-size:12px; color:#888;">当前等级</div>
          <div style="font-size:18px; font-weight:700; color:{meta['color']};">
            {meta['emoji']} {level} · {meta['label']}
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    if st.sidebar.button("重新测试", use_container_width=True):
        clear_persisted_level()
        for k in list(st.session_state.keys()):
            if k.startswith("assess_"):
                del st.session_state[k]
        st.session_state.pop("user_level", None)
        st.rerun()
