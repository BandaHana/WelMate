"""模块4: 理财决策辅助 - 个股分析 + 持仓追踪 + 研报分析"""

import streamlit as st
import httpx

API_BASE = "http://localhost:8000/api/v1/decision"

st.title("📊 理财决策辅助")
st.markdown("> 实时行情分析 · 技能引用解析 · 研报智能分析")

tab1, tab2, tab3 = st.tabs(["🔍 个股分析", "📦 持仓追踪", "📄 研报分析"])

# ──────────────────────
# Tab 1: 个股分析
# ──────────────────────
with tab1:
    st.subheader("输入你关注的股票")

    col1, col2 = st.columns([2, 2])
    with col1:
        symbol = st.text_input("股票代码", placeholder="600519.SH / AAPL")
    with col2:
        name = st.text_input("股票名称", placeholder="贵州茅台 / Apple")

    if st.button("分析买入时机", type="primary", use_container_width=True):
        if not symbol or not name:
            st.warning("请完整填写股票代码和名称")
        else:
            with st.spinner("正在分析……"):
                try:
                    resp = httpx.post(
                        f"{API_BASE}/analyze",
                        json={"symbol": symbol, "name": name},
                        timeout=10,
                    )
                    data = resp.json()
                except Exception as e:
                    st.error(f"调用失败：{e}")
                    st.stop()

            st.success(data["verdict"])
            st.markdown(f"**分析理由**：{data['reason']}")

            st.markdown("**📖 本次分析引用的投资技巧：**")
            for skill in data["skills_used"]:
                st.info(skill)

            col1, col2, col3 = st.columns(3)
            col1.metric("当前价格", f"${data['price']}" if "$" not in str(data['price']) else data['price'])
            col2.metric("涨跌幅", f"{data['change_pct']:+.1f}%")
            col3.metric("估值水平", "偏低")

            if st.button("💳 模拟买入并追踪", use_container_width=True):
                resp = httpx.post(
                    f"{API_BASE}/buy",
                    json={"symbol": data["symbol"], "name": data["name"]},
                    timeout=5,
                )
                st.success(resp.json()["message"])

# ──────────────────────
# Tab 2: 持仓追踪
# ──────────────────────
with tab2:
    st.subheader("我的持仓追踪")
    try:
        resp = httpx.get(f"{API_BASE}/portfolio", timeout=5)
        portfolio = resp.json()
        if "message" in portfolio:
            st.info(portfolio["message"])
        else:
            for sym, info in portfolio.items():
                with st.container(border=True):
                    st.markdown(f"**{info['name']}（{sym}）**")
                    st.metric("持仓数量", info["shares"])
    except Exception as e:
        st.error(f"获取持仓失败：{e}")

# ──────────────────────
# Tab 3: 研报分析
# ──────────────────────
with tab3:
    st.subheader("上传企业研报获取分析")
    report_symbol = st.text_input("股票代码（研报用）", key="report_sym", placeholder="600519.SH")
    report_content = st.text_area("粘贴研报内容", placeholder="将研报的文字内容粘贴到这里……", height=200)

    if st.button("分析研报", use_container_width=True):
        if not report_symbol or not report_content:
            st.warning("请完整填写股票代码和研报内容")
        else:
            with st.spinner("正在分析研报……"):
                try:
                    resp = httpx.post(
                        f"{API_BASE}/analyze-report",
                        json={"symbol": report_symbol, "content": report_content},
                        timeout=10,
                    )
                    data = resp.json()
                except Exception as e:
                    st.error(f"分析失败：{e}")
                    st.stop()

            st.subheader("📋 分析结论")
            st.markdown(f"> {data['summary']}")

            col1, col2 = st.columns(2)
            with col1:
                st.error("⚠️ 风险提示")
                for pt in data["risk_points"]:
                    st.markdown(f"- {pt}")
            with col2:
                st.success("✅ 积极因素")
                for pt in data["positive_points"]:
                    st.markdown(f"- {pt}")

            st.info(f"💡 **建议**：{data['suggestion']}")
