#!/bin/bash
# 清理 WelMate 前端(Streamlit)和后端(uvicorn)进程
pkill -f "uvicorn backend.app" || true
pkill -f "streamlit run" || true
echo "WelMate 前后端进程已清理"
