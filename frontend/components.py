"""
公共UI组件
"""
import streamlit as st

def show_developing_placeholder(module_name: str):
    """显示“开发中”占位页面"""
    st.set_page_config(
        page_title=f"{module_name} - 开发中",
        page_icon="🚧",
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
            <h1 style="font-size: 72px; margin-bottom: 8px;">🚧</h1>
            <h2 style="color: #555; font-weight: 400;">{module_name} 模块</h2>
            <h3 style="color: #888; font-weight: 300; margin-top: 0;">正在开发中，敬请期待</h3>
            <p style="color: #aaa; font-size: 14px; margin-top: 32px;">
                ⏳ 预计将在下个版本上线
            </p>
        </div>
        """,
        unsafe_allow_html=True
    )