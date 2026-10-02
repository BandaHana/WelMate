"""Report evidence, metric checks and a local simulated portfolio."""
import json
from datetime import date
import streamlit as st
from frontend import api_client as api
from frontend.config import api_url

URL=api_url('decision')
st.title('理财决策辅助')
report_tab,metrics_tab,portfolio_tab=st.tabs(['研报文本解析','指标核对','模拟持仓'])
with report_tab:
    st.caption('粘贴研报或上传 UTF-8 文本，提取摘要及待核实线索。')
    with st.form('report_form'):
        symbol=st.text_input('标的代码（可选）')
        source=st.text_input('报告来源',value='用户提供研报文本')
        upload=st.file_uploader('上传研报文本',type=['txt','md'])
        content=st.text_area('研报正文',height=200,max_chars=50000)
        send=st.form_submit_button('解析研报')
    if send:
        try:
            if upload and upload.size > 200000:
                raise ValueError('研报文件过大')
            text=content if content.strip() else (upload.getvalue().decode('utf-8-sig') if upload else '')
            response=api.post(f'{URL}/analyze-report',json={'symbol':symbol,'source':source,'content':text},timeout=15)
            response.raise_for_status();st.session_state.report_result=response.json()
        except Exception:
            st.session_state.pop('report_result',None)
            st.error('解析失败：请提供 20–50000 字的 UTF-8 研报文本及来源。')
    result=st.session_state.get('report_result')
    if result:
        st.subheader('原文摘要');st.write(result['summary'])
        a,b=st.columns(2)
        with a:
            st.markdown('**风险线索**')
            for point in result['risk_points']:st.write(point)
            if not result['risk_points']:st.caption('未提取到匹配线索，不代表不存在风险。')
        with b:
            st.markdown('**改善线索**')
            for point in result['positive_points']:st.write(point)
        with st.expander('核对原文依据'):
            st.dataframe(result['evidence'],hide_index=True)
        st.caption(result['method']+' · '+result['source'])
        st.info(result['suggestion'])
with metrics_tab:
    st.caption('使用你录入或导入的数据进行核对；价格和指标不会自动刷新。')
    with st.form('metrics_form'):
        symbol=st.text_input('标的代码',value='DEMO')
        name=st.text_input('标的名称',value='教学示例')
        source=st.text_input('数据来源',value='用户手工录入')
        as_of=st.date_input('数据日期',value=date.today())
        imported=st.file_uploader('导入指标 JSON（可选）',type=['json'],help='字段：symbol、name、source、as_of、price、change_pct、pe、industry_pe、roe、debt_ratio、shares')
        values={}
        for key,label in [('price','价格'),('change_pct','涨跌幅（%）'),('pe','市盈率'),('industry_pe','行业市盈率'),('roe','ROE（%）'),('debt_ratio','资产负债率（%）')]:
            values[key]=st.number_input(label,value=None,step=.1,key=f'metric_{key}')
        shares=st.number_input('模拟股数',min_value=1,value=100,step=1)
        send=st.form_submit_button('核对指标')
    if send:
        try:
            payload=dict(symbol=symbol,name=name,source=source,as_of=as_of.isoformat(),shares=shares,**values)
            if imported:
                if imported.size>100000:raise ValueError('文件过大')
                payload=json.loads(imported.getvalue().decode('utf-8-sig'))
            response=api.post(f'{URL}/analyze',json=payload,timeout=10);response.raise_for_status()
            st.session_state.metrics_result=response.json();st.session_state.metrics_payload=payload
        except Exception:
            st.session_state.pop('metrics_result',None);st.session_state.pop('metrics_payload',None)
            st.error('核对失败：请检查代码、来源、日期和指标格式；价格必须为正数。')
    result=st.session_state.get('metrics_result')
    if result:
        st.subheader(f"{result['name']}（{result['symbol']}）")
        for fact in result['facts']:st.write(fact)
        for fact in result['comparisons']:st.info(fact)
        st.caption(f"来源：{result['source']} · 日期：{result['as_of']}")
        if result['missing_fields']:st.warning('尚缺：'+'、'.join(result['missing_fields']))
        for note in result['limitations']:st.caption(note)
        payload=st.session_state.metrics_payload
        if payload.get('price') and payload.get('shares') and st.button('保存为模拟持仓'):
            try:
                response=api.put(f"{URL}/portfolio/{payload['symbol']}",json=payload,timeout=10)
                response.raise_for_status();st.success('模拟持仓已保存');st.rerun()
            except Exception:st.error('保存失败，请重试。')
with portfolio_tab:
    st.caption('这是模拟记录；名义金额按录入价格计算，不代表当前市值。')
    try:
        response=api.get(f'{URL}/portfolio',timeout=10);response.raise_for_status()
        positions=response.json()['positions']
        if positions:
            st.dataframe(positions,hide_index=True)
            selected=st.selectbox('选择要移除的模拟持仓',[p['symbol'] for p in positions])
            if st.button('移除模拟持仓'):
                response=api.delete(f'{URL}/portfolio/{selected}',timeout=10);response.raise_for_status();st.rerun()
        else:st.info('暂无模拟持仓。')
    except Exception:st.error('模拟持仓加载或操作失败，请重试。')
