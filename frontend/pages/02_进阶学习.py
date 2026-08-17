"""模块2: 进阶理财学习 - 顶流金融博主经验聚合"""

import streamlit as st
import httpx

API_BASE = "http://localhost:8000/api/v1/advanced"

st.title("🎓 进阶理财学习")
st.markdown("> 精选各大平台顶流金融博主的选股、基金经验，附原文链接")

# ── 获取博主列表 ──
with st.spinner("加载博文列表……"):
    try:
        resp = httpx.get(f"{API_BASE}/posts", timeout=5)
        posts = resp.json()
    except Exception as e:
        st.error(f"无法连接后端：{e}")
        posts = []

# ── 博主筛选器 ──
bloggers = list(set(p["blogger"] for p in posts))
selected_blogger = st.selectbox("筛选博主", ["全部"] + bloggers)

filtered = posts
if selected_blogger != "全部":
    filtered = [p for p in posts if p["blogger"] == selected_blogger]

# ── 文章列表 ──
for post in filtered:
    with st.container(border=True):
        col1, col2 = st.columns([3, 1])
        with col1:
            st.markdown(f"### {post['title']}")
            st.markdown(f"👤 **{post['blogger']}** · 📱 {post['platform']}")
            st.markdown(post["summary"])
            # 要点展示
            for pt in post["key_points"]:
                st.markdown(f"- ✅ {pt}")
        with col2:
            st.metric("可信来源", "有视频链接")
            st.markdown(f"[🎬 观看原视频]({post['video_url']})")
        st.caption(f"📷 配图示意：{post['image_desc']}")
