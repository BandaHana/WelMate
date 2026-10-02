"""HTTP client carrying the local browser's anonymous learning token."""
from pathlib import Path
from uuid import UUID
import httpx
import streamlit as st
import streamlit.components.v1 as components

_browser_state = components.declare_component('welmate_browser_state', path=str(Path(__file__).parent / 'browser_state'))


def ensure_learner():
    if st.session_state.get('learner_id'):
        return
    result = _browser_state(key='browser_identity')
    if not result:
        st.caption('正在恢复你的学习记录……')
        st.stop()
    try:
        st.session_state.learner_id = str(UUID(result['learner_id']))
    except (ValueError, KeyError, TypeError):
        st.error('浏览器学习标识加载失败，请刷新重试。')
        st.stop()


def headers():
    return {'X-Learner-Id': st.session_state.learner_id}


def get(url, **kwargs):
    return httpx.get(url, headers=headers(), **kwargs)


def post(url, **kwargs):
    return httpx.post(url, headers=headers(), **kwargs)


def put(url, **kwargs):
    return httpx.put(url, headers=headers(), **kwargs)
