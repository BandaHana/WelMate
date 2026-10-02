"""模块2：进阶理财学习 - 顶流金融学习视频"""

import sys
from pathlib import Path

from frontend import api_client as httpx
import streamlit as st

sys.path.insert(0, str(Path(__file__).parent.parent))
from components import LEVEL_META, get_user_level  # noqa: E402

from frontend.config import api_url
from frontend.pathways import topic_links
API_URL = api_url("learning") + "/videos"

_user_level = get_user_level()

st.title(" 进阶理财学习")
if _user_level and _user_level in LEVEL_META:
    _meta = LEVEL_META[_user_level]
    st.markdown(
        f"> {_meta['emoji']} 当前等级 **{_user_level} · {_meta['label']}**"
        f" — 已为你预选该阶段视频，可在下方调整。"
    )
else:
    st.markdown("> 根据学习阶段和主题，选择适合自己的金融学习视频")

# 获取后端视频数据
try:
    with st.spinner("正在加载学习资源……"):
        response = httpx.get(API_URL, timeout=10)
        response.raise_for_status()
        result = response.json()
        videos = result.get("videos", [])
except Exception as error:
    st.error(f"无法获取视频数据：{error}")
    st.info("请确认后端服务正在运行：http://127.0.0.1:8000")
    videos = []

if videos:
    # 筛选选项
    levels = sorted({video["level"] for video in videos})
    topics = sorted({
        topic
        for video in videos
        for topic in video.get("topics", [])
    })

    col1, col2, col3 = st.columns(3)

    with col1:
        level_options = ["全部"] + levels
        # 已定级用户默认预选当前等级；若该等级暂无视频则回退到"全部"
        default_idx = 0
        if _user_level and _user_level in level_options:
            default_idx = level_options.index(_user_level)
        selected_level = st.selectbox(
            "学习阶段",
            level_options,
            index=default_idx,
        )

    with col2:
        selected_topic = st.selectbox(
            "学习主题",
            ["全部"] + topics,
        )

    with col3:
        keyword = st.text_input(
            "关键词搜索",
            placeholder="例如：基金、通胀、财务报表",
        )

    # 前端筛选
    filtered_videos = videos

    shared_topics=['全部']+sorted({t for v in videos for t in v.get('learning_topics',[])})
    hint=st.session_state.pop('video_theme',None)
    if hint in shared_topics:st.session_state.video_shared_theme=hint
    shared=st.selectbox('关联知识主题',shared_topics,key='video_shared_theme')
    state_filter=st.selectbox('学习记录筛选',['全部','已学完','收藏','稍后再学'])
    try:
        progress=httpx.get(API_URL+'/progress',timeout=10);progress.raise_for_status()
        states={r['bvid']:r for r in progress.json()['records']}
    except Exception:
        states={};st.warning('学习记录暂时无法加载。')
    if shared!='全部':filtered_videos=[v for v in filtered_videos if shared in v.get('learning_topics',[])]
    field={'已学完':'completed','收藏':'favorite','稍后再学':'later'}.get(state_filter)
    if field:filtered_videos=[v for v in filtered_videos if states.get(v['bvid'],{}).get(field)]

    if selected_level != "全部":
        filtered_videos = [
            video for video in filtered_videos
            if video["level"] == selected_level
        ]

    if selected_topic != "全部":
        filtered_videos = [
            video for video in filtered_videos
            if selected_topic in video.get("topics", [])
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

    st.caption(
        f"共收录 {len(videos)} 个视频，"
        f"当前筛选结果 {len(filtered_videos)} 个"
    )

    # 视频卡片
    if not filtered_videos:
        st.info('当前条件没有视频，可切换到“全部”阶段，或进入相关知识和案例继续学习。')
        if shared!='全部':topic_links(shared,'empty_video')
    for video in filtered_videos:
        with st.container(border=True):
            left, right = st.columns([4, 1])

            with left:
                st.subheader(video["title"])
                st.markdown(
                    f"UP主 **{video['creator']}**　"
                    f"视频平台 {video['platform']}　"
                    f"时长 {video['duration']}"
                )

                topic_text = "　".join(
                    f"`{topic}`"
                    for topic in video.get("topics", [])
                )
                st.markdown(
                    f" **适合阶段：** {video['level']}　"
                    f" **主题：** {topic_text}"
                )

                st.write(video["summary"])
                st.caption(f"资料状态：{video['audit_status']} · 核查时间：{video.get('checked_at') or '待核查'} · 发布时间：{video.get('published_at') or '待核查'}")
                st.caption(video['audit_note'])

                with st.expander("查看核心知识点"):
                    for point in video.get("key_points", []):
                        st.markdown(f"- {point}")

            with right:
                st.link_button(
                    "前往哔哩哔哩观看",
                    video["url"],
                    use_container_width=True,
                )

                st.caption(f"BV号：{video['bvid']}")
                saved=states.get(video['bvid'],{})
                for field,label in [('completed','已学完'),('favorite','收藏'),('later','稍后再学')]:
                    if st.button(('取消' if saved.get(field) else '标记')+label,key=f"{video['bvid']}_{field}"):
                        try:
                            result=httpx.put(f"{API_URL}/{video['bvid']}/progress",json={field:not saved.get(field,False)},timeout=10)
                            result.raise_for_status();st.rerun()
                        except Exception:st.error('学习状态保存失败，请重试。')
            for tag in video.get('learning_topics',[])[:2]:
                st.caption('继续学习：'+tag)
                topic_links(tag,f"video_{video['bvid']}_{tag}")
else:
    st.warning("当前没有可展示的视频资源。")
