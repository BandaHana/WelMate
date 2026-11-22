"""Report evidence, metric checks and persistent local stock watchlists."""
import json
from datetime import date
import streamlit as st
from backend.modules.learning.topics import topic_tags
from frontend import api_client as api
from frontend.config import api_url
from frontend.pathways import topic_links

URL=api_url('decision')
QUOTE_STATUS = {'daily_close': '日线收盘', 'closed_day': '非交易日', 'suspended': '停牌', 'unavailable': '资料缺失'}
QUOTE_DELIVERY = {'network': '数据源', 'cache': '缓存', 'stale_cache': '旧缓存', 'none': '未获取'}


def show_stock_quote(quote, *, include_volume=False):
    key = 'quote_card_search' if include_volume else 'quote_card_watchlist'
    with st.container(border=True, key=key):
        st.subheader(f"{quote['name']}（{quote['symbol']}）")
        price = quote.get('price')
        if price is not None:
            close_col, change_col, pe_col, pb_col = st.columns(4, gap='small')
            close_col.metric('收盘价', price)
            change = quote.get('change_pct')
            change_col.metric('涨跌幅', f'{change:+.2f}%' if change is not None else '资料缺失')
            for column, field, label in ((pe_col, 'pe_ttm', '滚动市盈率（PE）'), (pb_col, 'pb', '市净率（PB）')):
                value = quote.get(field)
                column.metric(label, value if value is not None else '资料缺失')

        status = QUOTE_STATUS.get(quote['status'], quote['status'])
        delivery = QUOTE_DELIVERY.get(quote['delivery'], quote['delivery'])
        metadata = [f'来源 {quote["source"]}', status, delivery]
        if quote.get('as_of'):
            metadata.insert(0, f'交易日期 {quote["as_of"]}')
        st.caption(' · '.join(metadata))
        if price is None:
            st.info(quote['message'])
        elif quote['delivery'] == 'stale_cache':
            st.warning(quote['message'])
        else:
            st.caption(quote['message'])
        st.link_button('数据源字段说明', quote['source_url'], type='tertiary')
        for warning in quote.get('warnings', []):
            st.warning(warning)

        if price is not None:
            with st.expander('成交量与指标口径' if include_volume else '指标口径'):
                st.caption(f"获取时间：{quote.get('fetched_at') or '未知'}")
                if include_volume:
                    for field, label in [('volume_lots', '成交量（手）'), ('volume_change_pct', '相对前一有数据交易日成交量变化（%）')]:
                        value = quote.get(field)
                        st.write(f"{label}：{value if value is not None else '资料缺失'}")
                    st.caption('成交量变化用于描述交易活跃度。')
                st.caption('涨跌幅以除权昨收为基准。比较 PE/PB 时应核对行业、利润质量和报告口径，亏损时常规 PE 比较不适用。')


def prefill_metrics(quote):
    state = st.session_state
    quote_date = date.fromisoformat(quote['as_of'])
    if (state.get('metric_symbol'), state.get('metric_as_of')) != (quote['symbol'], quote_date):
        for field in ('industry_pe', 'roe', 'debt_ratio'):
            state[f'metric_{field}'] = None
    state.update(
        metric_symbol=quote['symbol'],
        manual_stock_name=quote['name'],
        metric_source=quote['source'],
        metric_as_of=quote_date,
        metric_price=quote['price'],
        metric_change_pct=quote.get('change_pct'),
        metric_pe=quote.get('pe_ttm'),
    )
    # A previously uploaded JSON would take precedence over the prefilled fields.
    state.metrics_import_revision = state.get('metrics_import_revision', 0) + 1
    state.pop('metrics_result', None)
    state.pop('metrics_payload', None)


def show_related_topics(text, key):
    priority = {'财务': 0, '股票': 1, '风险与配置': 2}
    topics = sorted(topic_tags(text), key=lambda topic: priority.get(topic, len(priority)))
    for topic in topics[:2]:
        st.caption(f'继续学习：{topic}')
        topic_links(topic, f'{key}_{topic}')


st.title('理财决策辅助')
stock_tab,report_tab,metrics_tab,watch_tab=st.tabs(['股票资料查询','研报文本解析','手工指标核对','关注列表'])
with report_tab:
    st.caption('粘贴研报或上传 UTF-8 文本，提取摘要及待核实线索。')
    with st.form('report_form'):
        symbol=st.text_input('标的代码（可选）')
        source=st.text_input('报告来源',value='用户提供研报文本')
        upload=st.file_uploader('上传研报文本',type=['txt','md'])
        content=st.text_area('研报正文',height=200,max_chars=50000)
        send=st.form_submit_button('解析研报', type='primary')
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
        with st.expander('原文数字与上下文'):
            st.dataframe(result.get('numbers',[]),hide_index=True)
            st.caption('最多展示前 100 个原文数字与单位；报告期和财务含义仍需结合上下文核对。')
        st.caption(result['method']+' · '+result['source'])
        st.info(result['suggestion'])
        topic_text = ' '.join([result['summary'], *result['risk_points'], *result['positive_points']])
        show_related_topics(topic_text, 'report')
with metrics_tab:
    st.caption('使用你录入或导入的数据进行核对；价格和指标不会自动刷新。')
    st.session_state.setdefault('metric_source', '用户手工录入')
    with st.form('metrics_form'):
        symbol = st.text_input('标的代码', key='metric_symbol')
        name = st.text_input('标的名称', key='manual_stock_name')
        source = st.text_input('数据来源', key='metric_source')
        as_of = st.date_input('数据日期', key='metric_as_of')
        imported = st.file_uploader(
            '导入指标 JSON（可选）', type=['json'],
            key=f"metrics_import_{st.session_state.get('metrics_import_revision', 0)}",
            help='字段：symbol、name、source、as_of、price、change_pct、pe、industry_pe、roe、debt_ratio、shares',
        )
        values={}
        for key,label in [('price','价格'),('change_pct','涨跌幅（%）'),('pe','市盈率'),('industry_pe','行业市盈率'),('roe','ROE（%）'),('debt_ratio','资产负债率（%）')]:
            values[key]=st.number_input(label,value=None,step=.1,key=f'metric_{key}')
        shares=None
        send=st.form_submit_button('核对指标', type='primary')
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
        topic_text = ' '.join(['财务指标', result['name'], *result['facts'], *result['comparisons']])
        show_related_topics(topic_text, 'metrics')
with watch_tab:
    st.caption('关注列表只保存标的与查看记录，可以离线使用。')
    with st.form('watch_form'):
        code=st.text_input('关注代码',placeholder='600519 或 000001.SZ')
        label=st.text_input('关注名称')
        save=st.form_submit_button('添加关注')
    if save:
        try:
            response=api.put(f'{URL}/watchlist/{code}',json={'name':label},timeout=10)
            response.raise_for_status();st.success('已保存关注');st.rerun()
        except Exception:st.error('保存失败，请检查代码和名称。')
    try:
        response=api.get(f'{URL}/watchlist',timeout=10);response.raise_for_status()
        watch=response.json()
        if watch['items']:
            st.dataframe(watch['items'],hide_index=True)
            selected=st.selectbox('选择关注标的',watch['items'],format_func=lambda r:f"{r['name']}（{r['symbol']}）")
            if st.button('查看关注标的资料', type='primary'):
                response=api.get(f"{URL}/stocks/{selected['symbol']}",timeout=60);response.raise_for_status()
                st.session_state.stock_result=response.json();st.rerun()
            if st.button('移除关注', type='tertiary'):
                response=api.delete(f"{URL}/watchlist/{selected['symbol']}",timeout=10);response.raise_for_status();st.rerun()
            loaded=st.session_state.get('stock_result',{})
            if loaded.get('symbol')==selected['symbol']:
                show_stock_quote(loaded)
        else:st.info('暂无关注标的。')
        with st.expander('最近查看记录'):
            st.dataframe(watch['recent_views'],hide_index=True)
    except Exception:st.error('关注记录暂时无法加载，请重试。')
with stock_tab:
    with st.form('stock_search', border=False):
        field, action = st.columns([4, 1.15], gap='small', vertical_alignment='bottom')
        keyword = field.text_input('股票代码或名称', placeholder='例如：600519、贵州茅台')
        search = action.form_submit_button('查询股票', type='primary', width='stretch')
    if search:
        st.session_state.pop('stock_result',None)
        st.session_state.pop('stock_announcements',None)
        st.session_state.stock_candidates=[]
        try:
            if any(c.isdigit() for c in keyword):
                response=api.get(f'{URL}/stocks/{keyword.strip()}',timeout=60);response.raise_for_status()
                st.session_state.stock_result=response.json()
            else:
                response=api.get(f'{URL}/stocks/search',params={'keyword':keyword.strip()},timeout=15);response.raise_for_status()
                result=response.json();st.session_state.stock_candidates=result['stocks']
                if not result['stocks']:st.info(result.get('message','未找到匹配股票，可换名称或输入六位代码。'))
        except Exception:st.error('查询失败，请检查代码格式或后端连接。')
    if st.session_state.get('stock_candidates'):
        selected=st.selectbox('匹配股票',st.session_state.stock_candidates,format_func=lambda r:f"{r['name']}（{r['symbol']}）")
        if st.button('查看所选股票'):
            try:
                response=api.get(f"{URL}/stocks/{selected['symbol']}",timeout=60);response.raise_for_status()
                st.session_state.stock_result=response.json();st.session_state.pop('stock_announcements',None)
            except Exception:st.error('资料获取失败，请重试。')
    value=st.session_state.get('stock_result')
    if value:
        show_stock_quote(value, include_volume=True)
        if value.get('price') is not None:
            if st.button('带入手工指标核对', on_click=prefill_metrics, args=(value,)):
                st.success('已带入日线收盘资料，可在「手工指标核对」页签检查并提交。')
        cols=st.columns(3)
        with cols[0]:
            if st.button('刷新资料'):
                try:
                    response=api.get(f"{URL}/stocks/{value['symbol']}",params={'refresh':'true'},timeout=60);response.raise_for_status()
                    st.session_state.stock_result=response.json();st.rerun()
                except Exception:st.error('刷新失败，请重试。')
        with cols[1]:
            if st.button('关注这个标的'):
                response=api.put(f"{URL}/watchlist/{value['symbol']}",json={'name':value['name']},timeout=10)
                if response.is_success:st.success('已关注')
                else:st.error('关注保存失败')
        with cols[2]:
            if st.button('获取近期公司公告'):
                try:
                    response=api.get(f"{URL}/stocks/{value['symbol']}/announcements",timeout=15);response.raise_for_status()
                    st.session_state.stock_announcements={'symbol':value['symbol'],**response.json()}
                except Exception:st.error('公告暂时无法获取。')
        news=st.session_state.get('stock_announcements',{})
        if news.get('symbol')==value['symbol']:
            st.subheader('披露资料')
            if not news.get('items'):st.caption(news.get('message','最近三十天未返回公告；这不代表没有风险事项。'))
            for item in news.get('items',[]):
                st.link_button(f"{item['date']} · {item['title']}",item['url']);st.caption(item['source'])
