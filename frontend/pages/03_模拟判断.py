"""模块3: 模拟案例判断 - 真实历史案例 + 评分"""

import streamlit as st
import httpx

API_BASE = "http://localhost:8000/api/v1/simulation"

st.title("🎯 模拟案例判断")
st.markdown("> 基于真实历史案例，判断市场走向，获取评分与解析")

# ── 加载案例列表 ──
with st.spinner("加载案例库……"):
    try:
        resp = httpx.get(f"{API_BASE}/cases", timeout=5)
        cases = resp.json()
    except Exception as e:
        st.error(f"后端连接失败：{e}")
        cases = []

# ── 案例选择 ──
case_options = {f"{c['title']}（{c['year']}）": c for c in cases}
selected_title = st.selectbox("选择一个案例", list(case_options.keys()))
case = case_options[selected_title]

# ── 展示案例 ──
st.divider()
st.subheader("📋 案例背景")
st.markdown(case["background"])

if case["type"] == "premium":
    st.info("🔒 该案例为付费内容，当前可见但记录仅在付费后可查看")

st.divider()
st.subheader("🤔 接下来市场会怎么走？")

for opt in case["options"]:
    if st.button(opt["label"], key=opt["key"], use_container_width=True):
        with st.spinner("评分中……"):
            try:
                resp = httpx.post(
                    f"{API_BASE}/answer",
                    json={"case_id": case["id"], "choice": opt["key"]},
                    timeout=5,
                )
                result = resp.json()
            except Exception as e:
                st.error(f"提交失败：{e}")
                st.stop()

            # ── 结果显示 ──
            st.balloons() if result["correct"] else st.snow()

            if result["correct"]:
                st.success(f"✅ 正确！得分：{result['score']}/10")
            else:
                st.error(f"❌ 判断有误，得分：{result['score']}/10")

            st.info(f"📊 当前正确率：{result['correct_rate']}%（总答题数：{result['total_attempts']}）")

            with st.expander("📖 查看案例解析"):
                st.markdown(result["explanation"])

# ── 历史评估记录 ──
st.divider()
st.subheader("📊 我的评估记录")
try:
    resp = httpx.get(f"{API_BASE}/history", timeout=5)
    history = resp.json()
    if history["total_attempts"] > 0:
        col1, col2, col3 = st.columns(3)
        col1.metric("总答题数", history["total_attempts"])
        col2.metric("正确数", history["correct_count"])
        col3.metric("正确率", f"{history['correct_rate']}%")
    else:
        st.info("暂无记录，先答一题吧！")
except Exception:
    st.info("后端未连接，无法获取记录")
