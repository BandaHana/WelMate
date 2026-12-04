"""模块2：进阶理财学习 - 顶流金融学习视频"""

import sys
from pathlib import Path

from backend.modules.learning.topics import TOPICS
from frontend import api_client as httpx
import streamlit as st

sys.path.insert(0, str(Path(__file__).parent.parent))
from components import get_user_level  # noqa: E402

from frontend.config import api_url
from frontend.pathways import topic_links
API_URL = api_url("learning") + "/videos"

_user_level = get_user_level()

def _save_video_state(bvid, field, marked):
    try:
        result = httpx.put(f"{API_URL}/{bvid}/progress", json={field: not marked}, timeout=10)
        result.raise_for_status()
    except Exception:
        st.session_state.video_save_error = '学习状态保存失败，请重试。'
    else:
        st.session_state.video_save_error = None

def show_video_card(video, saved):
    bvid = video['bvid']
    learning_topics = video.get('learning_topics', [])
    actions = [('completed', '已学完'), ('favorite', '收藏'), ('later', '稍后再学')]
    with st.container(key=f"video_summary_{bvid}", gap="small"):
        st.subheader(video["title"])
        st.caption(" / ".join([video["creator"], video["duration"], video["level"], *learning_topics]))
        marks = [label for field, label in actions if saved.get(field)]
        if marks:
            st.caption("、".join(marks))

    with st.container(key=f"video_actions_{bvid}", horizontal=True, gap="xsmall"):
        st.link_button("前往观看", video["url"])
        for field, label in actions:
            marked = saved.get(field, False)
            if st.button(f"{'取消' if marked else '标记'}{label}", key=f"{bvid}_{field}", type="tertiary"):
                try:
                    result = httpx.put(f"{API_URL}/{bvid}/progress", json={field: not marked}, timeout=10)
                    result.raise_for_status()
                    st.session_state.video_progress_rev = st.session_state.get('video_progress_rev', 0) + 1
                    st.rerun()
                except Exception:
                    st.error('学习状态保存失败，请重试。')

    with st.expander("详情与延伸学习", type="compact"):
        st.write(video["summary"])
        if video.get("key_points"):
            st.markdown("**核心知识点**")
            for point in video.get("key_points", []):
                st.markdown(f"- {point}")
        if video.get('topics'):
            st.caption('细分标签 · ' + '、'.join(video['topics']))
        st.caption(
            ' · '.join([video['creator'], video['duration'], video['level'], *learning_topics])
        )
        if marks:
            st.caption(' · '.join(marks))

        with st.container(horizontal=True, gap="small"):
            st.link_button("前往观看", video["url"], type="primary")
            for field, label in actions:
                marked = saved.get(field, False)
                st.button(
                    f"{'取消' if marked else '标记'}{label}",
                    key=f"{bvid}_{field}",
                    type="tertiary",
                    on_click=_save_video_state,
                    args=(bvid, field, marked),
                )

        with st.expander("详情与延伸学习", type="compact", key=f"video_detail_{bvid}"):
            st.write(video["summary"])
            if video.get("key_points"):
                st.markdown("**核心知识点**")
                for point in video.get("key_points", []):
                    st.markdown(f"- {point}")
            if video.get('topics'):
                st.caption('细分标签 · ' + '、'.join(video['topics']))
            st.caption(
                f"{video['platform']} · {bvid} · 核查：{video.get('checked_at') or '待核查'}"
                f" · 发布：{video.get('published_at') or '待核查'}"
            )
            if video.get('audit_status') in {'pending', 'unconfirmed'}:
                st.caption('资料待核实')
            if video.get('audit_note'):
                st.caption(video['audit_note'])
            for tag in learning_topics[:2]:
                st.caption(f'继续学习 · {tag}')
                topic_links(tag, f"video_{bvid}_{tag}")


st.title("进阶理财学习", anchor=False)

# 获取后端视频数据
try:
    with st.spinner("正在加载学习资源……"):
        videos = httpx.cached_get_json(API_URL, timeout=10).get("videos", [])
except Exception as error:
    st.error(f"无法获取视频数据：{error}")
    st.info("请确认后端服务正在运行：http://127.0.0.1:8000")
    videos = []

if videos:
    levels = sorted({video["level"] for video in videos})
    shared_topics = ["全部", *TOPICS]
    hint = st.session_state.pop("video_theme", None)
    if hint in shared_topics:
        st.session_state.update(
            video_shared_theme=hint,
            video_level_filter="全部",
            video_keyword="",
            video_state_filter="全部",
        )
    st.session_state.setdefault("video_level_filter", _user_level if _user_level in levels else "全部")

    with st.container(key="video_filters", border=True):
        theme_col, level_col, search_col = st.columns([1, 0.85, 1.6], gap="small")
        shared = theme_col.selectbox("学习主题", shared_topics, key="video_shared_theme")
        selected_level = level_col.selectbox("学习阶段", ["全部", *levels], key="video_level_filter")
        keyword = search_col.text_input(
            "关键词搜索",
            placeholder="例如：基金、通胀、财务报表",
            help="搜索视频标题、简介和细分标签。",
            key="video_keyword",
        )

        state_filter = st.radio(
            "学习记录筛选", ["全部", "已学完", "收藏", "稍后再学"],
            key="video_state_filter", horizontal=True,
        )

    filtered_videos = videos
    try:
        progress = httpx.get(API_URL + '/progress', timeout=10)
        progress.raise_for_status()
        states = {r['bvid']: r for r in progress.json()['records']}
    except Exception:
        states = {}; st.warning('学习记录暂时无法加载。')
    video_save_error = st.session_state.pop('video_save_error', None)
    if video_save_error:
        st.error(video_save_error)
    if shared != '全部':
        filtered_videos = [v for v in filtered_videos if shared in v.get('learning_topics', [])]
    theme_has_videos = bool(filtered_videos)
    field={'已学完':'completed','收藏':'favorite','稍后再学':'later'}.get(state_filter)
    if field:filtered_videos=[v for v in filtered_videos if states.get(v['bvid'],{}).get(field)]

    if selected_level != "全部":
        filtered_videos = [
            video for video in filtered_videos
            if video["level"] == selected_level
        ]

    if keyword:
        keyword = keyword.strip().lower()
        filtered_videos = [
            video for video in filtered_videos
            if keyword in video.get("title", "").lower()
            or keyword in video.get("summary", "").lower()
            or any(
                keyword in topic.lower()
                for topic in video.get("topics", [])
            )
        ]

    st.caption(f"显示 {len(filtered_videos)} 个视频，共收录 {len(videos)} 个")

    # 视频卡片
    if not filtered_videos:
        if theme_has_videos:
            st.info('当前筛选条件下暂无视频，可调整学习阶段、关键词或学习记录筛选。')
        else:
            st.info(f'「{shared}」暂无视频，可继续查看相关知识或案例。')
        if shared != '全部':
            topic_links(shared, 'empty_video')
    with st.container(key="video_results", gap=None):
        for video in filtered_videos:
            with st.container(key=f"video_entry_{video['bvid']}", gap="small"):
                show_video_card(video, states.get(video["bvid"], {}))
else:
    st.warning("当前没有可展示的视频资源。")
