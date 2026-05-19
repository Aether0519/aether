"""CLI 入口"""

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


@app.command()
def chat() -> None:
    """进入交互对话模式"""
    console.print("[bold cyan]Aether 超级助理[/bold cyan] 已启动，输入消息开始对话（输入 quit 退出）")
    # TODO: Phase 4 实现
    console.print("[yellow]此功能将在 Phase 4 实现[/yellow]")


@app.command()
def run(task: str = typer.Argument(..., help="任务描述")) -> None:
    """执行一次任务"""
    console.print(f"[bold]执行任务:[/bold] {task}")
    # TODO: Phase 2 实现
    console.print("[yellow]此功能将在 Phase 2 实现[/yellow]")


@app.command()
def ask(question: str = typer.Argument(..., help="问题")) -> None:
    """单次问答"""
    console.print(f"[bold]问题:[/bold] {question}")
    # TODO: Phase 4 实现
    console.print("[yellow]此功能将在 Phase 4 实现[/yellow]")


# === 知识库命令 ===

@kb_app.command("add")
def kb_add(file_path: str = typer.Argument(..., help="文档路径")) -> None:
    """添加文档到知识库"""
    console.print(f"[bold]添加文档:[/bold] {file_path}")
    # TODO: Phase 3 实现


@kb_app.command("search")
def kb_search(query: str = typer.Argument(..., help="搜索关键词")) -> None:
    """搜索知识库"""
    console.print(f"[bold]搜索:[/bold] {query}")
    # TODO: Phase 3 实现


@kb_app.command("list")
def kb_list() -> None:
    """列出知识库中的文档"""
    # TODO: Phase 3 实现


# === OKR 命令 ===

@okr_app.command("set")
def okr_set(objective: str = typer.Argument(..., help="目标")) -> None:
    """设置 OKR 目标"""
    console.print(f"[bold]设置目标:[/bold] {objective}")
    # TODO: Phase 7 实现


@okr_app.command("track")
def okr_track() -> None:
    """查看 OKR 进度"""
    # TODO: Phase 7 实现


# === 健康命令 ===

@health_app.command("log")
def health_log(
    metric: str = typer.Argument(..., help="指标类型 (sleep/exercise/mood)"),
    value: str = typer.Argument(..., help="数值"),
) -> None:
    """记录健康数据"""
    console.print(f"[bold]记录:[/bold] {metric} = {value}")
    # TODO: Phase 8 实现


# === 信息命令 ===

@info_app.command("summary")
def info_summary() -> None:
    """今日信息摘要"""
    # TODO: Phase 5 实现


@info_app.command("feed")
def info_feed() -> None:
    """查看信息流"""
    # TODO: Phase 5 实现


# === 工作命令 ===

@work_app.command("add")
def work_add(file_path: str = typer.Argument(..., help="工作文档路径")) -> None:
    """添加工作文档"""
    console.print(f"[bold]添加工作文档:[/bold] {file_path}")
    # TODO: Phase 6 实现


@work_app.command("search")
def work_search(query: str = typer.Argument(..., help="搜索关键词")) -> None:
    """搜索工作知识库"""
    console.print(f"[bold]搜索:[/bold] {query}")
    # TODO: Phase 6 实现


if __name__ == "__main__":
    app()
