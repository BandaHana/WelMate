"""WelMate 财伴 - Streamlit 主入口"""

import sys
from pathlib import Path

import streamlit as st

# 让 `from components import ...` 在 streamlit 运行时可用
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).parent))

from components import (  # noqa: E402
    get_user_level,
    hydrate_level_from_localstorage,
    level_assessment_dialog,
    render_sidebar_assessment_entry,
    render_sidebar_level_card,
    sync_level_to_localstorage,
)
from frontend.api_client import ensure_learner

st.set_page_config(
    page_title="WelMate 财伴",
    layout="wide",
    initial_sidebar_state="expanded",
)
ensure_learner()

# ── 用户定级（首次访问弹窗） ───────────────────────────
# 1. 若 URL 没有等级但 localStorage 有，用一段 JS 把等级补到 URL 并整页重载一次。
# 2. 若仍无等级（新用户），弹定级测试 dialog；完成后等级写入 query param + localStorage。
# 3. 若等级已存在，同步到 localStorage 并在侧边栏显示当前等级与"重新测试"入口。
# 如果本次会话已经记住了等级，就不要再用 localStorage 做整页重载；
# 页面切换/rerun 时 session_state 仍在，优先使用它，避免 URL query 丢失导致重复弹窗。
if not st.session_state.get("user_level"):
    hydrate_level_from_localstorage()
_current_level = get_user_level()

# 自动弹定级测试的条件：
# - 尚无等级；
# - 且测试已在进行中/已完成（需要继续展示 dialog），或本次会话还没展示过引导页。
# 这样用户关闭/跳过引导后，切换到其他页面不会再次被弹窗打断。
if _current_level is None:
    _auto_show_dialog = (
        st.session_state.get("assess_started")
        or st.session_state.get("assess_finished")
        or not st.session_state.get("assess_intro_seen", False)
    )
    if _auto_show_dialog:
        level_assessment_dialog()
else:
    st.session_state.user_level = _current_level
    sync_level_to_localstorage(_current_level)

# ── 侧边栏导航 ──
st.sidebar.markdown('<div id="sidebar-brand">WelMate财伴</div>', unsafe_allow_html=True)

if _current_level is not None:
    render_sidebar_level_card()
elif not (
    st.session_state.get("assess_started")
    or st.session_state.get("assess_finished")
):
    # 用户跳过/关闭了首次定级弹窗时，在侧边栏提供入口，而不是每次切页都强弹。
    render_sidebar_assessment_entry()

# 使用 st.navigation 多页导航
pages = {
    "基础认知": st.Page("pages/01_基础认知.py", title="基础理财认知"),
    "进阶学习": st.Page("pages/02_进阶学习.py", title="进阶理财学习"),
    "模拟判断": st.Page("pages/03_模拟判断.py", title="模拟案例判断"),
    "决策辅助": st.Page("pages/04_决策辅助.py", title="理财决策辅助"),
}

st.markdown(
    """
    <style>
    #sidebar-brand {
        font-size: 1.5rem;
        font-weight: 700;
        padding-bottom: 0.75rem;
        border-bottom: 1px solid rgba(128, 128, 128, 0.25);
        margin-bottom: 0.75rem;
    }
    section[data-testid="stSidebar"] > div,
    div[data-testid="stSidebar"] > div {
        display: flex;
        flex-direction: column;
    }
    section[data-testid="stSidebar"] div:has(> #sidebar-brand),
    div[data-testid="stSidebar"] div:has(> #sidebar-brand) {
        order: -1;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

pg = st.navigation(list(pages.values()), position="sidebar")
pg.run()
