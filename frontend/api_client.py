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


def stream_chat(url, payload, sources):
    import json
    completed = False
    with httpx.stream('POST', url, json=payload, headers=headers(), timeout=90) as response:
        response.raise_for_status()
        kind = ''
        for line in response.iter_lines():
            if line.startswith('event: '):
                kind = line[7:]
            elif line.startswith('data: '):
                data = json.loads(line[6:])
                if kind == 'sources':
                    sources.extend(data)
                elif kind == 'delta':
                    yield data
                elif kind == 'error':
                    yield '\n\n' + data + '\n\n'
                elif kind == 'done':
                    completed = True
    if not completed:
        raise RuntimeError('问答响应中断，请重试')


def delete(url, **kwargs):
    return httpx.delete(url, headers=headers(), **kwargs)
