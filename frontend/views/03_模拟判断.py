"""Historical risk exercises and personal practice history."""
import streamlit as st
from uuid import uuid4
from frontend import api_client as api
from frontend.config import api_url

URL = api_url('simulation')
st.title('模拟案例判断')
st.caption('根据案例中的已知条件判断风险；历史结果不代表未来收益。')
try:
    response = api.get(f'{URL}/cases',timeout=10)
    response.raise_for_status()
    cases = response.json()
except Exception:
    st.error('案例加载失败，请刷新重试。'); st.stop()
if not cases:
    st.info('暂无可用案例。'); st.stop()
case = st.selectbox('选择案例',cases,format_func=lambda c:c['title'])
key = f"case_{case['id']}"
state = st.session_state.setdefault(key, {'attempt_id':str(uuid4()),'feedback':None})
st.markdown(case['background'])
st.write(case['question'])
with st.form(f'{key}_form'):
    option = st.radio('你的判断',case['options'],format_func=lambda o:f"{o['key']}. {o['label']}",index=None,disabled=state['feedback'] is not None)
    send = st.form_submit_button('提交判断',disabled=state['feedback'] is not None)
if send and option is None:
    st.warning("请先选择一个选项。")
if send and option is not None:
    try:
        response=api.post(f'{URL}/answer',json={'case_id':case['id'],'choice':option['key'],'attempt_id':state['attempt_id']},timeout=10)
        response.raise_for_status()
        state['feedback']=response.json()
        st.rerun()
    except Exception:
        st.error('提交失败，请重试；同一次作答不会重复计分。')
if state['feedback']:
    feedback=state['feedback']
    (st.success if feedback['correct'] else st.warning)(f"本次得分 {feedback['score']} · 正确选项 {feedback['correct_letter']}")
    st.markdown(feedback['explanation'])
    if st.button('再练一次'):
        st.session_state[key]={'attempt_id':str(uuid4()),'feedback':None}
        st.rerun()
for source in case.get('sources',[]):
    st.link_button(source['title'],source['url'])
st.divider()
st.subheader('我的练习记录')
try:
    response=api.get(f'{URL}/history',timeout=10);response.raise_for_status()
    history=response.json()
    a,b=st.columns(2)
    a.metric('作答次数',history['total_attempts']);b.metric('正确率',f"{history['correct_rate']}%")
    if history['recent']:
        st.dataframe(history['recent'],hide_index=True)
except Exception:
    st.caption('记录暂时无法加载，请刷新重试。')
