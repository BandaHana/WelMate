"""FinAca 西索财学 - Streamlit 主入口"""

import streamlit as st

st.set_page_config(
    page_title="FinAca 西索财学",
    page_icon="💰",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── 侧边栏导航 ──
st.sidebar.markdown("# 💰 FinAca")
st.sidebar.markdown("##### 西索财学 — 成长陪伴式理财助手")
st.sidebar.divider()

# 使用 st.navigation 多页导航

pages = {
    "📚 基础认知": st.Page("pages/01_基础认知.py", title="基础理财认知", icon="📚"),
    "🎓 进阶学习": st.Page("pages/02_进阶学习.py", title="进阶理财学习", icon="🎓"),
    "🎯 模拟判断": st.Page("pages/03_模拟判断.py", title="模拟案例判断", icon="🎯"),
    "📊 决策辅助": st.Page("pages/04_决策辅助.py", title="理财决策辅助", icon="📊"),
}

pg = st.navigation(list(pages.values()), position="sidebar")
pg.run()
