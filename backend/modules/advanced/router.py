"""模块2: 进阶理财学习 - API 路由"""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import List

from .data import get_all_posts

router = APIRouter()


class PostResponse(BaseModel):
    id: int
    title: str
    blogger: str
    platform: str
    summary: str
    key_points: List[str]
    video_url: str
    image_desc: str


@router.get("/posts", response_model=List[PostResponse])
def list_posts(blogger: str = ""):
    """获取博主文章列表，可按博主名筛选"""
    posts = get_all_posts()
    if blogger:
        posts = [p for p in posts if blogger in p["blogger"]]
    return [PostResponse(**p) for p in posts]


@router.get("/posts/{post_id}", response_model=PostResponse)
def get_post(post_id: int):
    """获取单篇博文详情"""
    posts = get_all_posts()
    for p in posts:
        if p["id"] == post_id:
            return PostResponse(**p)
    raise HTTPException(status_code=404, detail="文章不存在")
