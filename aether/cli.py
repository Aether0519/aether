"""CLI 入口"""

from __future__ import annotations

import asyncio

import typer
from rich.console import Console

from aether import __version__

app = typer.Typer(
    name="aether",
    help="Aether・以太全域主脑中枢 — 个人全域主脑式 AI 智能生态系统",
    no_args_is_help=True,
)
console = Console()


def version_callback(value: bool) -> None:
    if value:
        console.print(f"[bold cyan]Aether[/bold cyan] v{__version__}")
        raise typer.Exit()


@app.callback()
def main(
    version: bool = typer.Option(
        False, "--version", "-v", callback=version_callback, is_eager=True,
        help="显示版本号",
    ),
) -> None:
    """Aether・以太全域主脑中枢"""


# === 子命令组 ===

kb_app = typer.Typer(help="超级知识库管理")
info_app = typer.Typer(help="全域信息研判")
okr_app = typer.Typer(help="OKR 目标管理")
health_app = typer.Typer(help="健康管理")
work_app = typer.Typer(help="工作知识库")

app.add_typer(kb_app, name="kb")
app.add_typer(info_app, name="info")
app.add_typer(okr_app, name="okr")
app.add_typer(health_app, name="health")
app.add_typer(work_app, name="work")


def _create_brain():
    """创建主脑实例（带搜索工具和子 Agent）"""
    from aether.core.llm.mimo import MiMoProvider
    from aether.core.tools.search import web_search_tool, read_webpage_tool
    from aether.brain.master import MasterBrain
    from aether.modules.assistant.chat import AssistantAgent

    llm = MiMoProvider()

    # 创建主脑
    brain = MasterBrain(llm)
    brain.register_search_tool(web_search_tool)

    # 注册子 Agent（带搜索工具）
    assistant = AssistantAgent(llm)
    assistant.register_tool(web_search_tool)
    assistant.register_tool(read_webpage_tool)
    brain.register_agent(assistant)

    return brain


def _create_assistant():
    """创建助理 Agent（带搜索工具）"""
    from aether.core.llm.mimo import MiMoProvider
    from aether.core.tools.search import web_search_tool, read_webpage_tool
    from aether.modules.assistant.chat import AssistantAgent

    llm = MiMoProvider()
    agent = AssistantAgent(llm)
    agent.register_tool(web_search_tool)
    agent.register_tool(read_webpage_tool)
    return agent


@app.command()
def run(task: str = typer.Argument(..., help="任务描述")) -> None:
    """执行任务（主脑调度，支持联网搜索）"""
    brain = _create_brain()

    async def _run():
        result = await brain.execute(task)
        console.print()
        console.print(result)

    try:
        asyncio.run(_run())
    except Exception as e:
        console.print(f"\n[bold red]错误:[/bold red] {e}")
        raise typer.Exit(1)


@app.command()
def chat() -> None:
    """进入交互对话模式（流式输出，支持联网搜索）"""
    agent = _create_assistant()

    console.print("[bold cyan]Aether 超级助理[/bold cyan] 已启动")
    console.print("[dim]输入消息开始对话，quit/exit 退出[/dim]\n")

    while True:
        try:
            user_input = console.input("[bold green]> [/bold green]")
        except (EOFError, KeyboardInterrupt):
            console.print("\n[dim]再见[/dim]")
            break

        if not user_input.strip():
            continue
        if user_input.strip().lower() in ("quit", "exit", "q"):
            console.print("[dim]再见[/dim]")
            break

        console.print()
        full_response = ""

        async def _stream():
            nonlocal full_response
            async for chunk in agent.think_stream_with_tools(user_input):
                console.print(chunk, end="", highlight=False)
                full_response += chunk
            console.print()

        try:
            asyncio.run(_stream())
        except Exception as e:
            console.print(f"\n[bold red]错误:[/bold red] {e}")
            console.print("[dim]请检查 API Key 是否配置正确[/dim]")

        console.print()


@app.command()
def ask(question: str = typer.Argument(..., help="问题")) -> None:
    """单次问答（支持联网搜索）"""
    agent = _create_assistant()

    async def _run():
        async for chunk in agent.think_stream_with_tools(question):
            console.print(chunk, end="", highlight=False)
        console.print()

    try:
        asyncio.run(_run())
    except Exception as e:
        console.print(f"\n[bold red]错误:[/bold red] {e}")
        raise typer.Exit(1)


@app.command()
def stats() -> None:
    """查看 Token 消耗统计"""
    from aether.core.llm.token import token_tracker

    today = token_tracker.get_daily_stats()
    month = token_tracker.get_monthly_stats()

    console.print("[bold cyan]Token 消耗统计[/bold cyan]\n")
    console.print(f"今日: {today['total_tokens']:,} tokens ({today['request_count']} 次请求)")
    console.print(f"本月: {month['total_tokens']:,} tokens ({month['request_count']} 次请求)")
    console.print(f"\n{token_tracker.summary_by_agent()}")


# === 知识库命令 ===

@kb_app.command("add")
def kb_add(file_path: str = typer.Argument(..., help="文档路径")) -> None:
    """添加文档到知识库"""
    console.print(f"[bold]添加文档:[/bold] {file_path}")
    console.print("[yellow]此功能将在 Phase 3 实现[/yellow]")


@kb_app.command("search")
def kb_search(query: str = typer.Argument(..., help="搜索关键词")) -> None:
    """搜索知识库"""
    console.print(f"[bold]搜索:[/bold] {query}")
    console.print("[yellow]此功能将在 Phase 3 实现[/yellow]")


@kb_app.command("list")
def kb_list() -> None:
    """列出知识库中的文档"""
    console.print("[yellow]此功能将在 Phase 3 实现[/yellow]")


# === OKR 命令 ===

@okr_app.command("set")
def okr_set(objective: str = typer.Argument(..., help="目标")) -> None:
    """设置 OKR 目标"""
    console.print(f"[bold]设置目标:[/bold] {objective}")
    console.print("[yellow]此功能将在 Phase 7 实现[/yellow]")


@okr_app.command("track")
def okr_track() -> None:
    """查看 OKR 进度"""
    console.print("[yellow]此功能将在 Phase 7 实现[/yellow]")


# === 健康命令 ===

@health_app.command("log")
def health_log(
    metric: str = typer.Argument(..., help="指标类型 (sleep/exercise/mood)"),
    value: str = typer.Argument(..., help="数值"),
) -> None:
    """记录健康数据"""
    console.print(f"[bold]记录:[/bold] {metric} = {value}")
    console.print("[yellow]此功能将在 Phase 8 实现[/yellow]")


# === 信息命令 ===

@info_app.command("summary")
def info_summary() -> None:
    """今日信息摘要"""
    console.print("[yellow]此功能将在 Phase 5 实现[/yellow]")


@info_app.command("feed")
def info_feed() -> None:
    """查看信息流"""
    console.print("[yellow]此功能将在 Phase 5 实现[/yellow]")


# === 工作命令 ===

@work_app.command("add")
def work_add(file_path: str = typer.Argument(..., help="工作文档路径")) -> None:
    """添加工作文档"""
    console.print(f"[bold]添加工作文档:[/bold] {file_path}")
    console.print("[yellow]此功能将在 Phase 6 实现[/yellow]")


@work_app.command("search")
def work_search(query: str = typer.Argument(..., help="搜索关键词")) -> None:
    """搜索工作知识库"""
    console.print(f"[bold]搜索:[/bold] {query}")
    console.print("[yellow]此功能将在 Phase 6 实现[/yellow]")


if __name__ == "__main__":
    app()
