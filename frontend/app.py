"""WelMate 财伴 - Streamlit 主入口"""

import streamlit as st

st.set_page_config(
    page_title="WelMate 财伴",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── 侧边栏导航 ──
st.sidebar.markdown('<div id="sidebar-brand">WelMate财伴</div>', unsafe_allow_html=True)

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
