"""Historical prompts, separate scoring and topic review."""
import streamlit as st
from uuid import uuid4
from frontend import api_client as api
from frontend.config import api_url
from frontend.pathways import topic_links

URL = api_url('simulation')


def reset_case_difficulty():
    st.session_state.case_difficulty_filter = '全部'


def show_feedback(feedback, show_prompt=False, key='current_feedback'):
    if show_prompt and feedback.get('known_information'):
        with st.expander('作答时的资料'):
            st.caption('判断日期：'+feedback['decision_at'])
            st.write(feedback['known_information'])
            for i,source in enumerate(feedback.get('sources',[])):
                st.link_button(f"{source['title']}（{source['published']}）",source['url'],key=f'{key}_known_{i}')
    scores=feedback.get('scores',[])
    if scores:
        st.dataframe([{'评分项':r['dimension'],'得分':r['score'],'满分':r['max_score']} for r in scores],hide_index=True,key=f'{key}_scores')
    for answer in feedback.get('answer_details',[]):
        st.markdown(f"**{answer['dimension']}**：{answer['question']}")
        st.write('你的选择：'+answer['selected'])
        st.write('参考选择：'+answer['reference'])
    if not feedback.get('answer_details') and feedback.get('correct_letter'):
        st.caption(f"旧版反馈的参考选项：判断 {feedback['correct_letter']}、事实 {feedback['fact_answer']}、依据 {feedback['reason_answer']}；没有保存当时的选项文字。")
    st.write(feedback.get('explanation',''))
    if feedback.get('outcome'):
        st.subheader('提交后复盘')
        st.write(feedback['outcome']);st.caption(feedback['alternative'])
        for i,source in enumerate(feedback.get('outcome_sources',[])):
            st.link_button(f"{source['title']}（{source['published']}）",source['url'],key=f'{key}_outcome_{i}')


st.title('模拟案例判断')
st.caption('仅依据判断时点已公开的材料和题目条件作答；后续资料在提交后显示。')
try:
    response = api.get(f'{URL}/cases',timeout=10); response.raise_for_status()
    cases = response.json()
except Exception:
    st.error('案例加载失败，请刷新重试。'); st.stop()
if not cases:
    st.info('暂无可用案例。'); st.stop()
themes = ['全部'] + sorted({c['theme'] for c in cases})
hint = st.session_state.pop('case_theme', None)
if hint in themes:
    st.session_state.case_theme_filter = hint
    reset_case_difficulty()
with st.container(key='case_filters'):
    theme_col, difficulty_col, case_col = st.columns([1, 0.85, 2], gap='small')
    theme = theme_col.selectbox('案例主题', themes, key='case_theme_filter')
    difficulty = difficulty_col.selectbox('案例难度', ['全部'] + sorted({c['difficulty'] for c in cases}), key='case_difficulty_filter')
    filtered = [c for c in cases if (theme=='全部' or c['theme']==theme) and (difficulty=='全部' or c['difficulty']==difficulty)]
    case = case_col.selectbox('选择案例', filtered, format_func=lambda c: c['title'])
if case is not None:
    key = f"case_{case['id']}"
    state = st.session_state.setdefault(key, {'attempt_id':str(uuid4()),'feedback':None})
    with st.container(border=True):
        case_kind = '历史资料练习' if case['historical'] else '教学假设'
        metadata = f"{case_kind} · {case['difficulty']}"
        if case['historical']:
            metadata += f" · 判断日期 {case['decision_at']}"
        st.caption(metadata)
        st.markdown('**情境**')
        st.write(case['background'])
        if case['known_information'] != case['background']:
            st.markdown('**已知资料**')
            st.write(case['known_information'])
        for source in case['sources']:
            st.link_button(f"{source['title']}（{source['published']}）", source['url'], type='tertiary')
    st.subheader('作答')
    with st.form(f'{key}_form'):
        disabled = state['feedback'] is not None
        st.markdown('**判断 · 4 分**')
        choice = st.radio(case['question'],case['options'],format_func=lambda o:f"{o['key']}. {o['label']}",index=None,disabled=disabled)
        st.markdown('**事实识别 · 3 分**')
        fact = st.radio(case['fact_question'],case['fact_options'],format_func=lambda o:f"{o['key']}. {o['label']}",index=None,disabled=disabled)
        st.markdown('**判断依据与风险意识 · 3 分**')
        reason = st.radio(case['reason_question'],case['reason_options'],format_func=lambda o:f"{o['key']}. {o['label']}",index=None,disabled=disabled)
        send = st.form_submit_button('提交判断', type='primary', disabled=disabled)
    if send:
        if any(x is None for x in (choice,fact,reason)):
            st.warning('请完成判断、事实识别和主要依据三项选择。')
        else:
            try:
                response=api.post(f'{URL}/answer',json=dict(case_id=case['id'],choice=choice['key'],fact_choice=fact['key'],reason_choice=reason['key'],attempt_id=state['attempt_id']),timeout=10)
                response.raise_for_status(); state['feedback']=response.json(); st.rerun()
            except Exception:
                st.error('提交失败，请重试；同一次作答不会重复计分。')
    if state['feedback']:
        f=state['feedback']
        (st.success if f['correct'] else st.warning)(f"本次得分 {f['score']} / 10")
        show_feedback(f)
        topic_links(case['theme'],key)
        if st.button('再练一次'):
            st.session_state[key]={'attempt_id':str(uuid4()),'feedback':None}; st.rerun()
else:
    st.info('这个主题与难度组合暂无案例，可调整筛选条件。')
    st.button('重置难度为全部', on_click=reset_case_difficulty)
st.divider()
st.subheader('我的练习记录')
try:
    response=api.get(f'{URL}/history',timeout=10); response.raise_for_status()
    history=response.json()
    a,b=st.columns(2)
    a.metric('作答次数',history['total_attempts']);b.metric('满分率',f"{history['correct_rate']}%")
    if history['recent']:
        st.dataframe([{'案例':r['title'],'主题':r['theme'] or '旧版未记录','判断选项':r['choice'],'总分':r['score'],'作答时间':r['created_at']} for r in history['recent']],hide_index=True)
        selected=st.selectbox('回看一条记录',history['recent'],format_func=lambda r:f"{r['title']} · {r['score']} 分 · {r['created_at']}")
        if st.button('查看记录解析'):
            result=api.get(f"{URL}/attempts/{selected['attempt_id']}",timeout=10);result.raise_for_status()
            show_feedback(result.json(),show_prompt=True,key='history_feedback')
    for i,review in enumerate(history['review_topics']):
        st.markdown(f"**建议复习：{review['theme']}** · {review['reason']}")
        topic_links(review['theme'],f'review_{i}')
except Exception:
    st.caption('记录暂时无法加载，请刷新重试。')
