"""WelMate 财伴 - Streamlit 主入口"""

import sys
from base64 import b64encode
from pathlib import Path

import streamlit as st

# 让 `from components import ...` 在 streamlit 运行时可用
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).parent))

from components import (  # noqa: E402
    get_user_level,
    hydrate_level_from_localstorage,
    level_assessment_dialog,
    render_assessment_entry,
    render_level_menu,
    sync_level_to_localstorage,
)
from frontend.api_client import ensure_learner


def _svg_data_uri(path: Path) -> str:
    return f"data:image/svg+xml;base64,{b64encode(path.read_bytes()).decode('ascii')}"


assets = Path(__file__).with_name("assets")
brand_mark = _svg_data_uri(assets / "welmate-mark.svg")
market_art = _svg_data_uri(assets / "welmate-market.svg")

st.set_page_config(
    page_title="WelMate 财伴",
    page_icon=brand_mark,
    layout="wide",
)
st.html(Path(__file__).with_name("styles.css"))
pages = [
    st.Page("views/01_基础认知.py", title="基础理财认知"),
    st.Page("views/02_进阶学习.py", title="进阶理财学习"),
    st.Page("views/03_模拟判断.py", title="模拟案例判断"),
    st.Page("views/04_决策辅助.py", title="理财决策辅助"),
]
pg = st.navigation(pages, position="hidden")
ensure_learner()

# ── 用户定级（首次访问弹窗） ───────────────────────────
# 1. 自定义组件恢复浏览器等级后，将等级补到 session_state 和 URL。
# 2. 若仍无等级（新用户），弹定级测试 dialog；完成后等级写入 query param + localStorage。
# 3. 若等级已存在，同步到 localStorage 并在顶部显示等级入口。
# 如果本次会话已经记住了等级，直接使用会话值；
# 页面切换/rerun 时 session_state 仍在，优先使用它，避免 URL query 丢失导致重复弹窗。
if not st.session_state.get("user_level"):
    hydrate_level_from_localstorage()
_current_level = get_user_level()

if _current_level is not None:
    st.session_state.user_level = _current_level
    sync_level_to_localstorage(_current_level)

_show_initial_assessment = _current_level is None and (
    st.session_state.get("assess_started")
    or st.session_state.get("assess_finished")
    or not st.session_state.get("assess_intro_seen", False)
)
if _show_initial_assessment or st.session_state.get("assess_retest_requested"):
    level_assessment_dialog()

with st.container(key="welmate_header", gap="small"):
    st.html(
        f'<div class="welmate-brand"><img class="welmate-mark" src="{brand_mark}" alt="">'
        '<p>WelMate <span>财伴</span></p></div>',
        width="content",
    )
    with st.container(key="welmate_level", horizontal=True, horizontal_alignment="right"):
        if _current_level is not None:
            render_level_menu(_current_level)
        elif not (st.session_state.get("assess_started") or st.session_state.get("assess_finished")):
            render_assessment_entry()
    with st.container(key="welmate_nav", horizontal=True, gap="small"):
        for index, page in enumerate(pages):
            key = "welmate_active_page" if page.url_path == pg.url_path else f"welmate_page_{index}"
            with st.container(key=key):
                st.page_link(page, width="stretch")
    st.html(f'<img class="welmate-market-art" src="{market_art}" alt="">')

pg.run()
