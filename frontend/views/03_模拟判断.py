"""Historical prompts, separate scoring and topic review."""

from uuid import uuid4

import streamlit as st

from frontend import api_client as api
from frontend.config import api_url
from frontend.pathways import topic_links

URL = api_url('simulation')


def reset_case_difficulty():
    st.session_state.case_difficulty_filter = '全部'


def show_source_links(sources, key):
    for i, source in enumerate(sources):
        st.link_button(
            f"{source['title']}（{source['published']}）", source['url'],
            key=f'{key}_{i}', type='tertiary',
        )


def show_feedback(feedback, *, show_prompt=False, key='current_feedback'):
    if show_prompt and feedback.get('known_information'):
        with st.expander('作答时的资料'):
            st.caption(f"判断时点：{feedback['decision_at']}")
            st.write(feedback['known_information'])
            show_source_links(feedback.get('sources', []), f'{key}_known')

    scores = feedback.get('scores', [])
    if scores:
        with st.container(key=f'{key}_dimensions'):
            for column, part in zip(st.columns(len(scores), gap='small'), scores):
                column.metric(part['dimension'], f"{part['score']} / {part['max_score']}")

    for idx, answer in enumerate(feedback.get('answer_details', [])):
        with st.container(key=f"{key}_answer_{idx}"):
            st.markdown(f"**{answer['dimension']}** · {answer['question']}")
            st.write('你的选择：' + answer['selected'])
            st.write('参考选择：' + answer['reference'])
    if not feedback.get('answer_details') and feedback.get('correct_letter'):
        st.caption(
            f"旧版反馈的参考选项：判断 {feedback['correct_letter']}、事实 {feedback['fact_answer']}、"
            f"依据 {feedback['reason_answer']}。这条记录没有保存当时的选项文字。"
        )

    st.write(feedback.get('explanation', ''))
    if feedback.get('outcome'):
        st.markdown('#### 后续资料')
        st.write(feedback['outcome'])
        st.caption(feedback['alternative'])
        show_source_links(feedback.get('outcome_sources', []), f'{key}_outcome')


def show_case(case):
    key = f"case_{case['id']}"
    state = st.session_state.setdefault(key, {'attempt_id': str(uuid4()), 'feedback': None})
    st.subheader(case['title'])
    kind = '历史资料练习' if case['historical'] else '教学假设'
    metadata = [case['theme'], case['difficulty'], kind]
    if case['historical']:
        metadata.append(f"判断日期 {case['decision_at']}")
    st.caption(' / '.join(metadata))

    with st.container(key='case_workspace'):
        with st.container(key='case_material'):
            st.markdown('#### 情境与资料')
            st.write(case['background'])
            if case['known_information'] != case['background']:
                st.markdown('**已知资料**')
                st.write(case['known_information'])
            if case['sources']:
                with st.expander('查看题面来源', type='compact'):
                    show_source_links(case['sources'], f'{key}_prompt')

        with st.container(key='case_response'):
            feedback = state['feedback']
            if feedback:
                st.markdown('#### 作答复盘')
                status = st.success if feedback['correct'] else st.info
                status(f"本次得分 {feedback['score']} / 10")
                show_feedback(feedback)
                topic_links(case['theme'], key)
                if st.button('再练一次', key=f'{key}_retry'):
                    st.session_state[key] = {'attempt_id': str(uuid4()), 'feedback': None}
                    st.rerun()
                return

            with st.form(f"{key}_{state['attempt_id']}_form", border=False):
                st.markdown('#### 作答')
                questions = [
                    ('判断（4 分）', 'question', 'options', 'choice'),
                    ('事实识别（3 分）', 'fact_question', 'fact_options', 'fact_choice'),
                    ('判断依据与风险意识（3 分）', 'reason_question', 'reason_options', 'reason_choice'),
                ]
                selections = {}
                for label, question, options, field in questions:
                    st.markdown(f'**{label}**')
                    selections[field] = st.radio(
                        case[question], case[options], index=None,
                        format_func=lambda item: f"{item['key']}. {item['label']}",
                    )
                send = st.form_submit_button('提交判断', type='primary', width='stretch')

            if send:
                if any(item is None for item in selections.values()):
                    st.warning('请完成判断、事实识别和主要依据三项选择。')
                    return
                try:
                    response = api.post(f'{URL}/answer', json={
                        'case_id': case['id'],
                        'attempt_id': state['attempt_id'],
                        **{field: item['key'] for field, item in selections.items()},
                    }, timeout=10)
                    response.raise_for_status()
                    state['feedback'] = response.json()
                except Exception:
                    st.error('提交失败，请重试。')
                else:
                    st.rerun()


def render_practice():
    try:
        response = api.get(f'{URL}/cases', timeout=10)
        response.raise_for_status()
        cases = response.json()
    except Exception:
        st.error('案例加载失败，请刷新重试。')
        return

    if not cases:
        st.info('暂无可用案例。')
        return

    themes = ['全部', *sorted({case['theme'] for case in cases})]
    difficulties = ['全部', *sorted({case['difficulty'] for case in cases})]
    hint = st.session_state.pop('case_theme', None)
    if hint in themes:
        st.session_state.case_theme_filter = hint
        reset_case_difficulty()
        st.success(f"已为你筛选「{hint}」主题的案例")
    with st.container(key='case_filters'):
        theme_col, difficulty_col, case_col = st.columns([1, 0.85, 2], gap='small')
        theme = theme_col.selectbox('案例主题', themes, key='case_theme_filter')
        difficulty = difficulty_col.selectbox('案例难度', difficulties, key='case_difficulty_filter')
        filtered = [
            case for case in cases
            if (theme == '全部' or case['theme'] == theme)
            and (difficulty == '全部' or case['difficulty'] == difficulty)
        ]
        case = case_col.selectbox('选择案例', filtered, format_func=lambda item: item['title'])
    if case is None:
        st.info('这个主题与难度组合暂无案例，可调整筛选条件。')
        st.button('重置难度为全部', on_click=reset_case_difficulty)
        return
    show_case(case)


def render_history():
    try:
        response = api.get(f'{URL}/history', timeout=10)
        response.raise_for_status()
        history = response.json()
    except Exception:
        st.caption('记录暂时无法加载，请刷新重试。')
        return

    with st.container(key='history_stats'):
        attempts, passed = st.columns(2, gap='small')
        attempts.metric('作答次数', history['total_attempts'])
        passed.metric('满分率', f"{history['correct_rate']}%")
    if not history['recent']:
        st.caption('完成第一道案例后，可在这里回看。')
        return

    records = {record['attempt_id']: record for record in history['recent']}

    def record_label(attempt_id):
        record = records[attempt_id]
        return f"{record['title']}（{record['score']} 分，{record['created_at']}）"

    with st.container(key='history_review_panel'):
        entry, action = st.columns([3, 1], gap='small', vertical_alignment='bottom')
        selected = entry.selectbox('回看一条记录', list(records), format_func=record_label)
        if action.button('查看记录解析', width='stretch'):
            try:
                result = api.get(f'{URL}/attempts/{selected}', timeout=10)
                result.raise_for_status()
                st.session_state.case_review = (selected, result.json())
            except Exception:
                st.error('解析暂时无法加载，请重试。')
        review = st.session_state.get('case_review')
        if review and review[0] == selected:
            show_feedback(review[1], show_prompt=True, key='history_feedback')

    for i, review in enumerate(history['review_topics']):
        st.markdown(f"**建议复习：{review['theme']}** · {review['reason']}")
        topic_links(review['theme'], f'review_{i}')


st.title('模拟案例判断', anchor=False)
practice, history = st.tabs(['案例作答', '我的练习记录'], key='simulation_tabs')
with practice:
    render_practice()
with history:
    render_history()
