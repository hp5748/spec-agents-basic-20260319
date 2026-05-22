"""
Super Agent to Skill - CLI 入口

使用新架构（Runtime + SkillProvider + StreamAgent）的交互式 CLI。

使用方式:
    python main.py              # 交互模式
    python main.py --test       # 测试连接
"""

import asyncio
import sys
import logging
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from dotenv import load_dotenv
load_dotenv()

from src.core.runtime import Runtime
from src.tools.providers.skill_provider import SkillProvider
from src.tools.builtins import create_execute_python_tool
from src.agent.stream_agent import StreamAgent

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
logger = logging.getLogger(__name__)


async def run_interactive(runtime: Runtime):
    """交互式对话"""
    print("\n" + "=" * 50)
    print("  Super Agent - 交互模式")
    print("  输入 'exit' 或 'quit' 退出")
    print("  输入 'skills' 查看可用 Skill")
    print("  输入 '/refresh' 热刷新 Skills")
    print("=" * 50 + "\n")

    session_id = "cli-session"
    agent = StreamAgent(
        session_id=session_id,
        llm_client=runtime.llm_client,
        memory=runtime.memory,
        tool_registry=runtime.tool_registry,
    )

    while True:
        try:
            user_input = input("[You]: ").strip()
            if not user_input:
                continue

            if user_input.lower() in ["exit", "quit", "q"]:
                print("[*] 再见!")
                break

            if user_input.lower() == "/refresh":
                registered = runtime.refresh_skills()
                print(f"\n[Refresh] 已刷新 Skills ({len(registered)}):")
                for name in registered:
                    print(f"  - {name}")
                print()
                continue

            if user_input.lower() == "skills":
                tools = runtime.tool_registry.list_tool_names()
                print(f"\n[Skills] 可用工具 ({len(tools)}):")
                for name in tools:
                    tool = runtime.tool_registry.get(name)
                    desc = tool.description if tool else ""
                    print(f"  - {name}: {desc}")
                print()
                continue

            print("[Agent]: ", end="", flush=True)
            async for chunk in agent.chat_stream(user_input):
                print(chunk, end="", flush=True)
            print("\n")

        except KeyboardInterrupt:
            print("\n[*] 再见!")
            break
        except Exception as e:
            print(f"[Error] {e}\n")


async def main():
    import argparse

    parser = argparse.ArgumentParser(description="Super Agent")
    parser.add_argument("--test", action="store_true", help="测试 API 连接")
    args = parser.parse_args()

    # 初始化 Runtime
    runtime = Runtime()
    await runtime.initialize()

    # 注册 Skills
    skill_provider = SkillProvider("skills")
    registered = runtime.register_skill_provider(skill_provider)
    logger.info(f"已注册 {len(registered)} 个 Skills: {registered}")

    # 注册内置工具
    runtime.tool_registry.register_tool(create_execute_python_tool())

    if args.test:
        if runtime.llm_client:
            print("[*] 测试 API 连接...")
            success = await runtime.llm_client.test_connection()
            if success:
                print("[OK] API 连接成功")
            else:
                print("[X] API 连接失败")
        else:
            print("[X] LLM 客户端未初始化")
        return

    await run_interactive(runtime)
    await runtime.shutdown()


if __name__ == "__main__":
    asyncio.run(main())
