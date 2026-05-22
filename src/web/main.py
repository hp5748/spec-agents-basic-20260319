"""
FastAPI 应用入口

提供 Web 服务，包括：
- 静态文件服务（前端界面）
- 聊天 API（流式/非流式）
- 会话管理 API
"""

import logging
from pathlib import Path
from contextlib import asynccontextmanager

from dotenv import load_dotenv
load_dotenv()

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse

from .routes import chat_router, session_router
from .dependencies import set_runtime
from ..core.runtime import Runtime
from ..tools.providers.skill_provider import SkillProvider
from ..tools.builtins import create_execute_python_tool


logger = logging.getLogger(__name__)

STATIC_DIR = Path(__file__).parent.parent.parent / "static"


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期管理"""
    logger.info("正在初始化服务...")

    # 创建 Runtime 容器
    runtime = Runtime()
    await runtime.initialize()

    # 通过 SkillProvider 注册 Skills（agentskills.io 标准）
    skills_dir = Path(__file__).parent.parent.parent / "skills"
    skill_provider = SkillProvider(str(skills_dir))
    registered = runtime.register_skill_provider(skill_provider)
    logger.info(f"已注册 {len(registered)} 个 Skills: {registered}")

    # 注册内置工具
    runtime.tool_registry.register_tool(create_execute_python_tool())

    # 设置 Runtime 到依赖注入
    set_runtime(runtime)

    logger.info("服务初始化完成")
    yield

    # 关闭时清理
    logger.info("正在关闭服务...")
    await runtime.shutdown()
    logger.info("服务已关闭")


def create_app() -> FastAPI:
    """创建 FastAPI 应用"""
    app = FastAPI(
        title="Super Agent",
        description="智能对话 Agent，支持流式对话、记忆管理和 Skill 调用",
        version="2.0.0",
        lifespan=lifespan
    )

    # CORS 中间件
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # 注册 API 路由
    app.include_router(chat_router)
    app.include_router(session_router)

    # 挂载静态文件
    if STATIC_DIR.exists():
        app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
        logger.info(f"静态文件目录: {STATIC_DIR}")

    # 首页路由
    @app.get("/", response_class=FileResponse)
    async def index():
        index_file = STATIC_DIR / "index.html"
        if index_file.exists():
            return FileResponse(str(index_file))
        return {"message": "Super Agent API", "docs": "/docs"}

    # 健康检查
    @app.get("/health")
    async def health():
        return {"status": "healthy"}

    return app


# 创建应用实例
app = create_app()


if __name__ == "__main__":
    import uvicorn

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    )

    uvicorn.run(
        "src.web.main:app",
        host="0.0.0.0",
        port=8000,
        reload=True
    )
