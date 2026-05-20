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
def kb_add(
    file_path: str = typer.Argument(..., help="文档路径或 URL"),
    para: str = typer.Option("resource", "--para", "-p", help="PARA 分类: project/area/resource/archive"),
) -> None:
    """添加文档到知识库"""
    import asyncio
    from aether.modules.knowledge.loader import load_file, load_url
    from aether.modules.knowledge.chunker import chunk_text
    from aether.modules.knowledge.store import KnowledgeStore

    store = KnowledgeStore()

    async def _add():
        # 判断是 URL 还是本地文件
        if file_path.startswith("http://") or file_path.startswith("https://"):
            console.print(f"[bold]加载网页:[/bold] {file_path}")
            text = await load_url(file_path)
            title = file_path.split("//")[-1][:50]
            source = file_path
        else:
            from pathlib import Path
            p = Path(file_path).expanduser()
            console.print(f"[bold]加载文件:[/bold] {p.name}")
            text = load_file(p)
            title = p.name
            source = str(p)

        chunks = chunk_text(text, source=source)
        doc_id = store.add_document(source, title, chunks, para=para)
        console.print(f"[green]已导入[/green] {title} (id={doc_id}, {len(chunks)} 块, PARA={para})")

    try:
        asyncio.run(_add())
    except FileNotFoundError as e:
        console.print(f"[bold red]错误:[/bold red] {e}")
        raise typer.Exit(1)
    except Exception as e:
        console.print(f"[bold red]错误:[/bold red] {e}")
        raise typer.Exit(1)


@kb_app.command("search")
def kb_search(
    query: str = typer.Argument(..., help="搜索关键词"),
    para: str = typer.Option(None, "--para", "-p", help="PARA 分类筛选"),
    top_k: int = typer.Option(5, "--top-k", "-k", help="返回结果数量"),
) -> None:
    """搜索知识库"""
    from aether.modules.knowledge.store import KnowledgeStore
    from aether.modules.knowledge.rag import format_search_results

    store = KnowledgeStore()
    results = store.search(query, top_k=top_k, para_filter=para)
    console.print(format_search_results(results))


@kb_app.command("list")
def kb_list(
    para: str = typer.Option(None, "--para", "-p", help="PARA 分类筛选"),
) -> None:
    """列出知识库中的文档"""
    from aether.modules.knowledge.store import KnowledgeStore

    store = KnowledgeStore()
    docs = store.list_documents(para_filter=para)

    if not docs:
        console.print("[dim]知识库为空，用 `aether kb add` 导入文档[/dim]")
        return

    # 按 PARA 分组显示
    from collections import defaultdict
    by_para = defaultdict(list)
    for doc in docs:
        by_para[doc["para_category"]].append(doc)

    para_labels = {"project": "Projects", "area": "Areas", "resource": "Resources", "archive": "Archives"}
    for cat in ("project", "area", "resource", "archive"):
        cat_docs = by_para.get(cat, [])
        if not cat_docs:
            continue
        console.print(f"\n[bold cyan]{para_labels[cat]}:[/bold cyan]")
        for doc in cat_docs:
            console.print(f"  [{doc['id']}] {doc['title']}")

    console.print(f"\n共 {len(docs)} 个文档, {store.chunk_count} 个文本块")


@kb_app.command("move")
def kb_move(
    doc_id: int = typer.Argument(..., help="文档 ID"),
    para: str = typer.Argument(..., help="目标 PARA 分类: project/area/resource/archive"),
) -> None:
    """移动文档到另一个 PARA 分类"""
    from aether.modules.knowledge.store import KnowledgeStore

    store = KnowledgeStore()
    if store.move_to_para(doc_id, para):
        console.print(f"[green]文档 {doc_id} 已移至 {para}[/green]")
    else:
        console.print(f"[bold red]文档 {doc_id} 不存在[/bold red]")
        raise typer.Exit(1)


@kb_app.command("delete")
def kb_delete(
    doc_id: int = typer.Argument(..., help="文档 ID"),
) -> None:
    """删除文档"""
    from aether.modules.knowledge.store import KnowledgeStore

    store = KnowledgeStore()
    if store.delete_document(doc_id):
        console.print(f"[green]文档 {doc_id} 已删除[/green]")
    else:
        console.print(f"[bold red]文档 {doc_id} 不存在[/bold red]")
        raise typer.Exit(1)


@kb_app.command("scan")
def kb_scan(
    folder: str = typer.Option(None, "--folder", "-f", help="扫描文件夹路径（默认 data/documents）"),
    para: str = typer.Option("resource", "--para", "-p", help="PARA 分类"),
    watch: bool = typer.Option(False, "--watch", "-w", help="持续监听文件变化"),
) -> None:
    """扫描文件夹，自动导入新文档"""
    import asyncio
    from pathlib import Path
    from aether.config import AETHER_HOME
    from aether.modules.knowledge.loader import scan_folder, load_file
    from aether.modules.knowledge.chunker import chunk_text
    from aether.modules.knowledge.store import KnowledgeStore

    scan_dir = Path(folder).expanduser() if folder else AETHER_HOME / "data" / "documents"
    store = KnowledgeStore()

    def _do_scan() -> int:
        """执行一次扫描，返回新导入数量"""
        files = scan_folder(scan_dir)
        if not files:
            console.print(f"[dim]{scan_dir} 中没有找到支持的文档[/dim]")
            return 0

        # 获取已导入的路径
        existing = {doc["path"] for doc in store.list_documents()}
        new_files = [f for f in files if str(f) not in existing]

        if not new_files:
            console.print(f"[dim]没有新文档需要导入（已导入 {len(files)} 个）[/dim]")
            return 0

        imported = 0
        from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn, TaskProgressColumn

        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            BarColumn(),
            TaskProgressColumn(),
            console=console,
        ) as progress:
            task = progress.add_task("导入文档...", total=len(new_files))
            for f in new_files:
                try:
                    text = load_file(f)
                    chunks = chunk_text(text, source=str(f))
                    store.add_document(str(f), f.name, chunks, para=para, skip_rebuild=True)
                    imported += 1
                    progress.update(task, advance=1, description=f"[green]{imported}[/green] 已导入")
                except Exception as e:
                    progress.update(task, advance=1, description=f"[red]失败: {f.name}[/red]")

        # 批量导入完成后一次性建索引
        if imported > 0:
            console.print(f"[dim]正在建立索引 ({store.chunk_count} 个文本块)...[/dim]")
            store.rebuild_index()
            console.print(f"[green]索引建立完成[/green]")

        return imported

    console.print(f"[bold cyan]扫描:[/bold cyan] {scan_dir}\n")

    if not watch:
        count = _do_scan()
        console.print(f"\n导入完成: {count} 个新文档")
        return

    # 持续监听模式
    console.print("[dim]监听模式：按 Ctrl+C 退出[/dim]\n")
    import time
    try:
        while True:
            count = _do_scan()
            if count > 0:
                console.print(f"[green]新导入 {count} 个文档[/green]")
            time.sleep(5)  # 每 5 秒扫描一次
    except KeyboardInterrupt:
        console.print("\n[dim]已停止监听[/dim]")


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
