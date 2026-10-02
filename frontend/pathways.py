"""Topic links between local learning pages."""
import streamlit as st


def topic_links(theme, key):
    cols = st.columns(3)
    targets = [('复习知识', 'views/01_基础认知.py', 'review_theme'),
               ('相关视频', 'views/02_进阶学习.py', 'video_theme'),
               ('相关案例', 'views/03_模拟判断.py', 'case_theme')]
    for col, (label, page, state) in zip(cols, targets):
        with col:
            if st.button(label, key=f'{key}_{state}'):
                st.session_state[state] = theme
                st.switch_page(page)
