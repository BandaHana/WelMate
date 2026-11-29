"""HTTP client carrying the local browser's anonymous learning token."""
from pathlib import Path
from uuid import UUID
import httpx
import streamlit as st
import streamlit.components.v1 as components

_browser_state = components.declare_component('welmate_browser_state', path=str(Path(__file__).parent / 'browser_state'))


def ensure_learner():
    from frontend.assessment import LEVEL_VALUE
    hint = st.query_params.get('ul')
    command = st.session_state.get('browser_command')
    if command is None:
        command = {'action':'set','value':hint} if hint in LEVEL_VALUE else {'action':'read'}
    result = _browser_state(command=command, key='browser_identity')
    if isinstance(result, dict):
        try:
            st.session_state.learner_id = str(UUID(result['learner_id']))
            level = result.get('level')
            expected = command.get('value') if command['action']=='set' else None
            st.session_state.browser_level = level if command['action']=='read' or level == expected else None
        except (ValueError, KeyError, TypeError):
            st.error('浏览器学习标识加载失败，请刷新重试。')
            st.stop()
    if not st.session_state.get('learner_id'):
        st.caption('正在恢复你的学习记录……')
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


@st.cache_data(ttl=3600, show_spinner=False)
def cached_get_json(url, *, learner_id=None, params=None, timeout=None, rev=0):
    """GET 并解析 JSON，按 (url, learner_id, params, rev) 缓存。

    - 静态资源不传 learner_id，所有会话共享一份缓存；
    - 按用户隔离的数据必须传 learner_id，避免不同会话串数据；
    - 写入后要立即生效的数据，写入方把 rev 加 1 作为缓存键的一部分。
    """
    headers = {"X-Learner-Id": learner_id} if learner_id else {}
    response = httpx.get(url, headers=headers, params=params, timeout=timeout)
    response.raise_for_status()
    return response.json()
