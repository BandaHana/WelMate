"""模块1: 基础理财认知 - 半引导式AI知识学习"""

import streamlit as st
import httpx

API_BASE = "http://localhost:8000/api/v1/learning"

st.title("📚 基础理财认知")
st.markdown("> 半引导式 AI 知识学习 · 知识源自经典理财教材")

# ── 初始化会话状态 ──
if "chat_history" not in st.session_state:
    st.session_state.chat_history = []  # [(role, content), ...]

# ── 获取推荐选项 ──
with st.spinner("正在为你推荐学习话题……"):
    try:
        resp = httpx.get(f"{API_BASE}/recommend?count=3", timeout=5)
        recommend_topics = resp.json()["topics"]
    except Exception:
        recommend_topics = []

# ── 顶部：推荐选项卡片 ──
st.subheader("💡 今日推荐学习")
cols = st.columns(3)
for i, topic in enumerate(recommend_topics):
    with cols[i]:
        with st.container(border=True):
            st.markdown(f"**{topic['title']}**")
            st.caption(topic["summary"][:60] + "…")
            if st.button(f"学习 #{i+1}", key=f"rec_{i}"):
                st.session_state.chat_history.append(
                    ("user", f"我想学习：{topic['title']}")
                )
                with st.spinner("加载中……"):
                    resp = httpx.post(
                        f"{API_BASE}/chat",
                        json={"message": topic["title"]},
                        timeout=5,
                    )
                    data = resp.json()
                st.session_state.chat_history.append(
                    ("assistant", f"## {data['title']}\n\n{data['content']}")
                )
                st.rerun()

st.divider()

# ── 对话框 ──
st.subheader("💬 输入你感兴趣的理财知识点")

chat_col, btn_col = st.columns([5, 1])
with chat_col:
    user_input = st.text_input("", placeholder="例如：复利、资产配置、基金定投……", label_visibility="collapsed")

with btn_col:
    send = st.button("发送", type="primary", use_container_width=True)

if send and user_input.strip():
    st.session_state.chat_history.append(("user", user_input))
    with st.spinner("正在查询知识库……"):
        try:
            resp = httpx.post(
                f"{API_BASE}/chat",
                json={"message": user_input.strip()},
                timeout=10,
            )
            data = resp.json()
        except Exception as e:
            data = {"title": "请求失败", "content": f"无法连接后端服务：{e}"}
    st.session_state.chat_history.append(("assistant", f"## {data['title']}\n\n{data['content']}"))
    st.rerun()

# ── 聊天记录展示 ──
for role, content in st.session_state.chat_history:
    if role == "user":
        st.chat_message("user").write(content)
    else:
        st.chat_message("assistant").write(content)

# ── 底部知识来源声明 ──
st.divider()
st.caption("📖 知识来源：《富爸爸穷爸爸》《小狗钱钱》《漫步华尔街》《指数基金投资指南》等经典教材")
