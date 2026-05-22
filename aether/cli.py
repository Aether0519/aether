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
review_app = typer.Typer(help="自我迭代与复盘")
brain_app = typer.Typer(help="主脑巡检与规划")
work_app = typer.Typer(help="工作知识库")
sessions_app = typer.Typer(help="会话管理")
skill_app = typer.Typer(help="插件管理")
email_app = typer.Typer(help="邮件监控")
notify_app = typer.Typer(help="通知推送")

app.add_typer(kb_app, name="kb")
app.add_typer(info_app, name="info")
app.add_typer(okr_app, name="okr")
app.add_typer(health_app, name="health")
app.add_typer(review_app, name="review")
app.add_typer(brain_app, name="brain")
app.add_typer(work_app, name="work")
app.add_typer(sessions_app, name="sessions")
app.add_typer(skill_app, name="skill")
app.add_typer(email_app, name="email")
app.add_typer(notify_app, name="notify")


def _create_brain():
    """创建主脑实例（带搜索工具和子 Agent）"""
    from aether.core.llm.factory import create_provider
    from aether.core.tools.search import web_search_tool, read_webpage_tool
    from aether.brain.master import MasterBrain
    from aether.modules.assistant.chat import AssistantAgent

    llm = create_provider()

    # 创建主脑
    brain = MasterBrain(llm)
    brain.register_search_tool(web_search_tool)

    # 注册子 Agent（带搜索工具）
    assistant = AssistantAgent(llm)
    assistant.register_tool(web_search_tool)
    assistant.register_tool(read_webpage_tool)
    brain.register_agent(assistant)

    return brain


def _create_assistant(session_id: str | None = None):
    """创建助理 Agent（带搜索工具）"""
    from aether.core.llm.factory import create_provider
    from aether.core.tools.search import web_search_tool, read_webpage_tool
    from aether.modules.assistant.chat import AssistantAgent

    llm = create_provider()
    agent = AssistantAgent(llm, session_id=session_id)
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
def chat(
    resume: bool = typer.Option(False, "--resume", "-r", help="恢复最近一次会话"),
    session: str = typer.Option(None, "--session", "-s", help="恢复指定会话 ID"),
) -> None:
    """进入交互对话模式（流式输出，支持联网搜索）"""
    from aether.core.session import SessionManager

    session_id = None
    sm = SessionManager()

    if session:
        session_id = session
        msg_count = len(sm.load_messages(session_id, "assistant"))
        console.print(f"[dim]恢复会话: {session_id} ({msg_count} 条历史)[/dim]")
    elif resume:
        session_id = sm.get_latest_session("assistant")
        if session_id:
            msg_count = len(sm.load_messages(session_id, "assistant"))
            console.print(f"[dim]恢复最近会话: {session_id} ({msg_count} 条历史)[/dim]")
        else:
            console.print("[dim]没有找到历史会话，创建新会话[/dim]")

    agent = _create_assistant(session_id=session_id)

    console.print("[bold cyan]Aether 超级助理[/bold cyan] 已启动")
    console.print(f"[dim]会话 ID: {agent._session_id}[/dim]")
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


@app.command()
def web(
    host: str = typer.Option("127.0.0.1", "--host", "-h", help="监听地址"),
    port: int = typer.Option(8000, "--port", "-p", help="监听端口"),
) -> None:
    """启动 Web UI"""
    import uvicorn
    console.print(f"[bold cyan]Aether Web UI[/bold cyan] 启动中...")
    console.print(f"[dim]http://{host}:{port}[/dim]")
    uvicorn.run("aether.web.app:app", host=host, port=port, log_level="info")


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
            p = Path(file_path).expanduser().resolve()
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

        # 获取已导入的路径（统一用绝对路径比较）
        existing = {doc["path"] for doc in store.list_documents()}
        new_files = [f for f in files if str(f.resolve()) not in existing]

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
                    f_abs = f.resolve()
                    chunks = chunk_text(text, source=str(f_abs))
                    store.add_document(str(f_abs), f.name, chunks, para=para, skip_rebuild=True)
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
def okr_set(
    title: str = typer.Argument(..., help="目标描述"),
    deadline: str = typer.Option(None, "--deadline", "-d", help="截止日期 (YYYY-MM-DD)"),
) -> None:
    """创建 OKR 目标"""
    from aether.modules.okr.store import OKRStore

    store = OKRStore()
    obj_id = store.add_objective(title, deadline=deadline)
    console.print(f"[green]已创建目标[/green] #{obj_id}: {title}")
    if deadline:
        console.print(f"[dim]截止: {deadline}[/dim]")
    console.print(f"\n用 [bold]aether okr add-kr {obj_id} \"关键结果\"[/bold] 添加关键结果")


@okr_app.command("add-kr")
def okr_add_kr(
    obj_id: int = typer.Argument(..., help="目标 ID"),
    title: str = typer.Argument(..., help="关键结果描述"),
    deadline: str = typer.Option(None, "--deadline", "-d", help="截止日期"),
) -> None:
    """添加关键结果到目标"""
    from aether.modules.okr.store import OKRStore

    store = OKRStore()
    obj = store.get_objective(obj_id)
    if not obj:
        console.print(f"[bold red]目标 #{obj_id} 不存在[/bold red]")
        raise typer.Exit(1)

    kr_id = store.add_key_result(obj_id, title, deadline=deadline)
    console.print(f"[green]已添加 KR[/green] #{kr_id}: {title}")
    console.print(f"[dim]属于目标: {obj.title}[/dim]")


@okr_app.command("update")
def okr_update(
    kr_id: int = typer.Argument(..., help="关键结果 ID"),
    progress: int = typer.Argument(..., help="进度 (0-100)"),
) -> None:
    """更新关键结果进度"""
    from aether.modules.okr.store import OKRStore

    store = OKRStore()
    kr = store.get_key_result(kr_id)
    if not kr:
        console.print(f"[bold red]KR #{kr_id} 不存在[/bold red]")
        raise typer.Exit(1)

    progress = max(0, min(100, progress))
    status = "completed" if progress >= 100 else "active"
    store.update_key_result(kr_id, progress=progress, status=status)

    bar = _progress_bar(progress)
    if progress >= 100:
        console.print(f"[green]KR #{kr_id} 已完成![/green] {bar}")
    else:
        console.print(f"[cyan]KR #{kr_id}[/cyan] 进度: {bar} {progress}%")


@okr_app.command("done")
def okr_done(
    kr_id: int = typer.Argument(..., help="关键结果 ID"),
) -> None:
    """标记关键结果为完成"""
    from aether.modules.okr.store import OKRStore

    store = OKRStore()
    if not store.update_key_result(kr_id, progress=100, status="completed"):
        console.print(f"[bold red]KR #{kr_id} 不存在[/bold red]")
        raise typer.Exit(1)
    console.print(f"[green]KR #{kr_id} 已标记完成[/green]")


@okr_app.command("list")
def okr_list(
    status: str = typer.Option(None, "--status", "-s", help="筛选状态: active/completed/paused"),
) -> None:
    """列出所有 OKR 目标"""
    from aether.modules.okr.store import OKRStore

    store = OKRStore()
    objectives = store.list_objectives(status=status)

    if not objectives:
        console.print("[dim]暂无 OKR 目标，用 `aether okr set` 创建[/dim]")
        return

    for obj in objectives:
        progress = store.get_progress(obj.id)
        status_icon = {"active": "🔵", "completed": "✅", "paused": "⏸"}.get(obj.status, "⚪")
        bar = _progress_bar(int(progress["avg_progress"]))

        console.print(f"\n{status_icon} [bold]#{obj.id}[/bold] {obj.title}")
        if obj.deadline:
            console.print(f"   截止: {obj.deadline}")
        console.print(f"   进度: {bar} {progress['avg_progress']}% ({progress['completed']}/{progress['total']} 完成)")

        krs = store.list_key_results(obj.id)
        for kr in krs:
            kr_icon = "✅" if kr.status == "completed" else "⬜"
            kr_bar = _progress_bar(kr.progress)
            console.print(f"   {kr_icon} [dim]#{kr.id}[/dim] {kr.title}  {kr_bar} {kr.progress}%")


@okr_app.command("track")
def okr_track() -> None:
    """查看 OKR 进度总览"""
    from aether.modules.okr.store import OKRStore

    store = OKRStore()
    overview = store.get_all_progress()

    if not overview:
        console.print("[dim]暂无活跃目标[/dim]")
        return

    console.print("[bold cyan]OKR 进度总览[/bold cyan]\n")
    for item in overview:
        obj = item["objective"]
        bar = _progress_bar(int(item["avg_progress"]))
        console.print(f"  {bar} {item['avg_progress']}%  [bold]{obj.title}[/bold]  ({item['completed']}/{item['total']} KR 完成)")

    # 统计
    total_objs = len(overview)
    total_krs = sum(item["total"] for item in overview)
    done_krs = sum(item["completed"] for item in overview)
    console.print(f"\n[dim]共 {total_objs} 个目标, {done_krs}/{total_krs} 个 KR 已完成[/dim]")


@okr_app.command("delete")
def okr_delete(
    obj_id: int = typer.Argument(..., help="目标 ID"),
    force: bool = typer.Option(False, "--force", "-f", help="跳过确认"),
) -> None:
    """删除 OKR 目标及其关键结果"""
    from aether.modules.okr.store import OKRStore

    store = OKRStore()
    obj = store.get_objective(obj_id)
    if not obj:
        console.print(f"[bold red]目标 #{obj_id} 不存在[/bold red]")
        raise typer.Exit(1)

    if not force:
        krs = store.list_key_results(obj_id)
        console.print(f"即将删除目标: [bold]{obj.title}[/bold] (含 {len(krs)} 个关键结果)")
        confirm = console.input("[yellow]确认删除? (y/N): [/yellow]")
        if confirm.lower() != "y":
            console.print("[dim]已取消[/dim]")
            return

    store.delete_objective(obj_id)
    console.print(f"[green]已删除目标 #{obj_id}[/green]")


def _progress_bar(progress: int, width: int = 10) -> str:
    """生成进度条"""
    filled = int(width * progress / 100)
    empty = width - filled
    if progress >= 100:
        return f"[green]{'█' * filled}{'░' * empty}[/green]"
    elif progress >= 60:
        return f"[cyan]{'█' * filled}{'░' * empty}[/cyan]"
    else:
        return f"[yellow]{'█' * filled}{'░' * empty}[/yellow]"


# === 健康命令 ===

@health_app.command("log")
def health_log(
    metric: str = typer.Argument(..., help="指标: sleep/exercise/mood/weight/water/heart_rate"),
    value: float = typer.Argument(..., help="数值"),
    note: str = typer.Option("", "--note", "-n", help="备注"),
    date: str = typer.Option(None, "--date", "-d", help="日期 (YYYY-MM-DD，默认今天)"),
) -> None:
    """记录健康数据"""
    from aether.modules.health.store import HealthStore, METRIC_TYPES

    if metric not in METRIC_TYPES:
        console.print(f"[bold red]不支持的指标: {metric}[/bold red]")
        console.print(f"可选: {', '.join(METRIC_TYPES.keys())}")
        raise typer.Exit(1)

    store = HealthStore()
    info = METRIC_TYPES[metric]
    record_id = store.log(metric, value, note=note, date=date)
    d = date or __import__("datetime").datetime.now().strftime("%Y-%m-%d")
    console.print(f"[green]{info['icon']} 已记录[/green] {info['label']}: {value} {info['unit']} ({d})")


@health_app.command("today")
def health_today() -> None:
    """查看今日健康数据"""
    from aether.modules.health.store import HealthStore, METRIC_TYPES

    store = HealthStore()
    records = store.get_today()

    if not records:
        console.print("[dim]今日暂无记录，用 `aether health log` 记录[/dim]")
        return

    today = __import__("datetime").datetime.now().strftime("%Y-%m-%d")
    console.print(f"[bold cyan]今日健康数据[/bold cyan] ({today})\n")

    # 按指标分组
    by_metric: dict = {}
    for r in records:
        by_metric.setdefault(r.metric, []).append(r)

    for metric, recs in by_metric.items():
        info = METRIC_TYPES.get(metric, {})
        icon = info.get("icon", "📊")
        unit = info.get("unit", "")
        label = info.get("label", metric)
        values = [r.value for r in recs]
        avg = sum(values) / len(values)
        console.print(f"  {icon} {label}: {avg:.1f}{unit}")
        for r in recs:
            note_str = f"  [{r.note}]" if r.note else ""
            console.print(f"    {r.value}{unit}{note_str}  (id={r.id})")


@health_app.command("summary")
def health_summary(
    days: int = typer.Option(7, "--days", "-d", help="统计天数"),
) -> None:
    """健康数据摘要"""
    from aether.modules.health.store import HealthStore, METRIC_TYPES

    store = HealthStore()
    summary = store.get_summary(days=days)

    if not summary:
        console.print(f"[dim]最近 {days} 天暂无记录[/dim]")
        return

    console.print(f"[bold cyan]健康摘要[/bold cyan] (近 {days} 天)\n")
    for metric, data in summary.items():
        icon = data["icon"]
        label = data["label"]
        unit = data["unit"]
        avg = data["avg"]
        count = data["count"]
        good = data.get("good_range")

        # 判断是否在健康范围
        status = ""
        if good:
            if good[0] <= avg <= good[1]:
                status = "[green]✓ 正常[/green]"
            elif avg < good[0]:
                status = "[yellow]↓ 偏低[/yellow]"
            else:
                status = "[yellow]↑ 偏高[/yellow]"

        console.print(f"  {icon} {label}: 平均 {avg}{unit} (最新 {data['latest']}{unit})  {status}")
        console.print(f"    范围: {data['min']}-{data['max']}{unit} | {count} 条记录")


@health_app.command("trend")
def health_trend(
    metric: str = typer.Argument(..., help="指标类型"),
    days: int = typer.Option(14, "--days", "-d", help="统计天数"),
) -> None:
    """查看健康指标趋势"""
    from aether.modules.health.store import HealthStore, METRIC_TYPES

    if metric not in METRIC_TYPES:
        console.print(f"[bold red]不支持的指标: {metric}[/bold red]")
        raise typer.Exit(1)

    store = HealthStore()
    trend = store.get_trend(metric, days=days)
    info = METRIC_TYPES[metric]

    if not trend:
        console.print(f"[dim]暂无 {info['label']} 数据[/dim]")
        return

    console.print(f"[bold cyan]{info['icon']} {info['label']}趋势[/bold cyan] (近 {days} 天)\n")

    # 简易ASCII图表
    max_val = max(t["avg"] for t in trend)
    bar_width = 20
    for t in trend:
        bar_len = int(bar_width * t["avg"] / max_val) if max_val > 0 else 0
        bar = "█" * bar_len + "░" * (bar_width - bar_len)
        console.print(f"  {t['date']}  {bar} {t['avg']}{info['unit']}")


@health_app.command("list")
def health_list(
    metric: str = typer.Option(None, "--metric", "-m", help="筛选指标"),
    days: int = typer.Option(7, "--days", "-d", help="天数"),
) -> None:
    """列出健康记录"""
    from aether.modules.health.store import HealthStore, METRIC_TYPES

    store = HealthStore()
    records = store.get_range(days=days, metric=metric)

    if not records:
        console.print("[dim]暂无记录[/dim]")
        return

    console.print(f"[bold cyan]健康记录[/bold cyan] (近 {days} 天)\n")
    for r in records:
        info = METRIC_TYPES.get(r.metric, {})
        icon = info.get("icon", "📊")
        unit = info.get("unit", "")
        note_str = f"  [{r.note}]" if r.note else ""
        console.print(f"  [{r.id}] {r.record_date} {icon} {info.get('label', r.metric)}: {r.value}{unit}{note_str}")


@health_app.command("delete")
def health_delete(
    record_id: int = typer.Argument(..., help="记录 ID"),
) -> None:
    """删除健康记录"""
    from aether.modules.health.store import HealthStore

    store = HealthStore()
    if store.delete_record(record_id):
        console.print(f"[green]已删除记录 #{record_id}[/green]")
    else:
        console.print(f"[bold red]记录 #{record_id} 不存在[/bold red]")
        raise typer.Exit(1)


# === 信息命令 ===

@info_app.command("add")
def info_add(
    url: str = typer.Argument(..., help="RSS 源 URL"),
    category: str = typer.Option("general", "--category", "-c", help="分类: tech/finance/industry/general"),
) -> None:
    """添加 RSS 订阅源"""
    import asyncio
    from aether.modules.info.feed import FeedStore, fetch_feed

    store = FeedStore()

    async def _add():
        console.print(f"[bold]解析 RSS 源:[/bold] {url}")
        info = await fetch_feed(url)
        feed_id = store.add_feed(url, title=info["title"], category=category)
        console.print(f"[green]已添加[/green] {info['title']} (id={feed_id}, 分类={category})")
        console.print(f"[dim]包含 {len(info['entries'])} 篇文章，运行 aether info fetch 抓取[/dim]")

    try:
        asyncio.run(_add())
    except ValueError as e:
        console.print(f"[bold red]错误:[/bold red] {e}")
        raise typer.Exit(1)
    except Exception as e:
        console.print(f"[bold red]错误:[/bold red] {e}")
        raise typer.Exit(1)


@info_app.command("list")
def info_list(
    category: str = typer.Option(None, "--category", "-c", help="按分类筛选"),
) -> None:
    """列出已订阅的 RSS 源"""
    from aether.modules.info.feed import FeedStore

    store = FeedStore()
    feeds = store.list_feeds(category=category)

    if not feeds:
        console.print("[dim]暂无订阅源，用 `aether info add` 添加[/dim]")
        return

    console.print(f"[bold cyan]RSS 订阅源[/bold cyan] (共 {len(feeds)} 个)\n")
    for f in feeds:
        last = f.last_fetched[:16] if f.last_fetched else "未抓取"
        console.print(f"  [{f.id}] {f.title}")
        console.print(f"      {f.url}")
        console.print(f"      分类={f.category} | 上次抓取: {last}")
        console.print()


@info_app.command("remove")
def info_remove(
    feed_id: int = typer.Argument(..., help="RSS 源 ID"),
) -> None:
    """删除 RSS 订阅源"""
    from aether.modules.info.feed import FeedStore

    store = FeedStore()
    if store.remove_feed(feed_id):
        console.print(f"[green]已删除 RSS 源 {feed_id}[/green]")
    else:
        console.print(f"[bold red]RSS 源 {feed_id} 不存在[/bold red]")
        raise typer.Exit(1)


@info_app.command("fetch")
def info_fetch(
    full_text: bool = typer.Option(False, "--full-text", "-f", help="抓取文章全文（更慢）"),
) -> None:
    """抓取所有 RSS 源的最新文章"""
    import asyncio
    from aether.modules.info.feed import FeedStore, fetch_and_store

    store = FeedStore()
    if store.feed_count() == 0:
        console.print("[dim]暂无订阅源，用 `aether info add` 添加[/dim]")
        return

    console.print(f"[bold]正在抓取 {store.feed_count()} 个 RSS 源...[/bold]\n")

    async def _fetch():
        result = await fetch_and_store(store, fetch_full_text=full_text)
        console.print(f"\n[green]抓取完成[/green]")
        console.print(f"  源: {result['feeds']} 个")
        console.print(f"  新增: {result['new_articles']} 篇文章")
        if result["errors"]:
            console.print(f"  [red]失败: {result['errors']} 个源[/red]")
        console.print(f"  总计: {store.article_count()} 篇文章")

    try:
        asyncio.run(_fetch())
    except Exception as e:
        console.print(f"\n[bold red]错误:[/bold red] {e}")
        raise typer.Exit(1)


@info_app.command("summary")
def info_summary(
    limit: int = typer.Option(30, "--limit", "-n", help="最多摘要文章数"),
) -> None:
    """今日信息摘要（LLM 生成）"""
    import asyncio
    from aether.core.llm.factory import create_provider
    from aether.modules.info.feed import FeedStore
    from aether.modules.info.analyzer import summarize_articles

    store = FeedStore()
    articles = store.get_today_articles()
    if not articles:
        # 如果今日没有，取最近的
        articles = store.get_unread_articles(limit=limit)
        if not articles:
            console.print("[dim]暂无文章，先运行 aether info fetch[/dim]")
            return
        console.print(f"[dim]今日无新文章，显示最近 {len(articles)} 篇[/dim]\n")
    else:
        console.print(f"[bold cyan]今日信息摘要[/bold cyan] ({len(articles)} 篇文章)\n")

    llm = create_provider()

    async def _summary():
        result = await summarize_articles(articles[:limit], llm)
        console.print(result)

    try:
        asyncio.run(_summary())
    except Exception as e:
        console.print(f"\n[bold red]错误:[/bold red] {e}")
        raise typer.Exit(1)


@info_app.command("analyze")
def info_analyze(
    topic: str = typer.Argument(..., help="分析话题"),
) -> None:
    """深度研判特定话题（RSS + 联网搜索 + LLM）"""
    import asyncio
    from aether.core.llm.factory import create_provider
    from aether.core.tools.search import web_search_tool
    from aether.modules.info.feed import FeedStore
    from aether.modules.info.analyzer import analyze_topic

    store = FeedStore()
    articles = store.get_unread_articles(limit=100)
    llm = create_provider()

    console.print(f"[bold cyan]深度研判:[/bold cyan] {topic}\n")
    console.print("[dim]信息源: RSS 文章 + 联网搜索[/dim]\n")

    async def _analyze():
        result = await analyze_topic(
            topic, articles, llm,
            search_func=web_search_tool.func,
        )
        console.print(result)

    try:
        asyncio.run(_analyze())
    except Exception as e:
        console.print(f"\n[bold red]错误:[/bold red] {e}")
        raise typer.Exit(1)


# === 复盘命令 ===

@review_app.command("today")
def review_today() -> None:
    """今日使用报告"""
    from aether.modules.review.store import MetricsStore

    store = MetricsStore()
    cmd_stats = store.get_command_stats(days=1)
    feature_stats = store.get_feature_stats(days=1)
    error_stats = store.get_error_stats(days=1)
    search_stats = store.get_search_stats(days=1)
    token_summary = store.get_token_summary(days=1)

    console.print("[bold cyan]今日使用报告[/bold cyan]\n")

    # 命令使用
    if cmd_stats:
        console.print("[bold]命令使用:[/bold]")
        for c in cmd_stats:
            console.print(f"  {c['name']}: {c['count']} 次")
    else:
        console.print("[dim]今日无命令使用记录[/dim]")

    # 功能使用
    if feature_stats:
        console.print("\n[bold]功能使用:[/bold]")
        for f in feature_stats:
            console.print(f"  {f['name']}: {f['count']} 次")

    # 搜索
    if search_stats.get("total", 0) > 0:
        console.print(f"\n[bold]搜索:[/bold] {search_stats['total']} 次")
        for q in search_stats.get("top_queries", []):
            console.print(f"  {q['name']}: {q['count']} 次")

    # Token 消耗
    if token_summary.get("total", 0) > 0:
        console.print(f"\n[bold]Token 消耗:[/bold] {token_summary['total']:,} ({token_summary['requests']} 次请求)")
        for a in token_summary.get("by_agent", []):
            console.print(f"  {a['name']}: {a['tokens']:,} tokens")

    # 错误
    if error_stats:
        console.print(f"\n[bold red]错误:[/bold red] {len(error_stats)} 种")
        for e in error_stats:
            console.print(f"  {e['name']}: {e['count']} 次")


@review_app.command("week")
def review_week() -> None:
    """本周复盘（LLM 生成）"""
    import asyncio
    from aether.core.llm.factory import create_provider
    from aether.modules.review.store import MetricsStore
    from aether.modules.review.analyzer import generate_review

    store = MetricsStore()
    stats = {
        "command_stats": store.get_command_stats(days=7),
        "feature_stats": store.get_feature_stats(days=7),
        "error_stats": store.get_error_stats(days=7),
        "search_stats": store.get_search_stats(days=7),
        "token_summary": store.get_token_summary(days=7),
        "daily_activity": store.get_daily_activity(days=7),
    }

    console.print("[bold cyan]本周复盘[/bold cyan]\n")
    console.print("[dim]正在生成复盘报告...[/dim]\n")

    llm = create_provider()

    async def _run():
        result = await generate_review(stats, llm)
        console.print(result)

    try:
        asyncio.run(_run())
    except Exception as e:
        console.print(f"\n[bold red]错误:[/bold red] {e}")
        raise typer.Exit(1)


@review_app.command("suggest")
def review_suggest() -> None:
    """优化建议"""
    import asyncio
    from aether.core.llm.factory import create_provider
    from aether.modules.review.store import MetricsStore
    from aether.modules.review.analyzer import generate_suggestions

    store = MetricsStore()
    stats = {
        "command_stats": store.get_command_stats(days=7),
        "feature_stats": store.get_feature_stats(days=7),
        "error_stats": store.get_error_stats(days=7),
    }

    console.print("[bold cyan]优化建议[/bold cyan]\n")
    console.print("[dim]正在分析使用数据...[/dim]\n")

    llm = create_provider()

    async def _run():
        result = await generate_suggestions(stats, llm)
        console.print(result)

    try:
        asyncio.run(_run())
    except Exception as e:
        console.print(f"\n[bold red]错误:[/bold red] {e}")
        raise typer.Exit(1)


@review_app.command("stats")
def review_stats(
    days: int = typer.Option(7, "--days", "-d", help="统计天数"),
) -> None:
    """查看使用统计"""
    from aether.modules.review.store import MetricsStore

    store = MetricsStore()
    cmd_stats = store.get_command_stats(days=days)
    feature_stats = store.get_feature_stats(days=days)
    error_stats = store.get_error_stats(days=days)
    search_stats = store.get_search_stats(days=days)
    daily_activity = store.get_daily_activity(days=days)

    console.print(f"[bold cyan]使用统计[/bold cyan] (近 {days} 天)\n")

    # 命令使用 TOP 10
    if cmd_stats:
        console.print("[bold]命令使用 TOP 10:[/bold]")
        for i, c in enumerate(cmd_stats[:10], 1):
            bar = "█" * min(20, c["count"])
            console.print(f"  {i:2}. {c['name']:<20} {bar} {c['count']}")

    # 功能使用
    if feature_stats:
        console.print("\n[bold]功能使用:[/bold]")
        for f in feature_stats:
            console.print(f"  {f['name']}: {f['count']} 次")

    # 搜索统计
    if search_stats.get("total", 0) > 0:
        console.print(f"\n[bold]搜索:[/bold] 共 {search_stats['total']} 次")
        for q in search_stats.get("top_queries", []):
            console.print(f"  {q['name']}: {q['count']} 次")

    # 错误
    if error_stats:
        console.print(f"\n[bold red]错误 TOP 5:[/bold red]")
        for e in error_stats[:5]:
            console.print(f"  {e['name']}: {e['count']} 次")

    # 每日活动量
    if daily_activity:
        console.print(f"\n[bold]每日活动量:[/bold]")
        max_total = max(d["total"] for d in daily_activity) if daily_activity else 1
        for d in daily_activity:
            bar_len = int(20 * d["total"] / max_total) if max_total > 0 else 0
            bar = "█" * bar_len
            console.print(f"  {d['date']}  {bar:<20} {d['total']} (cmd:{d['commands']} feat:{d['features']} search:{d['searches']} err:{d['errors']})")


@review_app.command("record")
def review_record(
    event_type: str = typer.Argument(..., help="事件类型: command/feature/error/search"),
    event_name: str = typer.Argument(..., help="事件名称"),
    detail: str = typer.Option("", "--detail", "-d", help="详情"),
) -> None:
    """手动记录事件（调试用）"""
    from aether.modules.review.store import MetricsStore

    store = MetricsStore()
    store.record(event_type, event_name, detail)
    console.print(f"[green]已记录[/green] {event_type}: {event_name}")


# === 主脑命令 ===

@brain_app.command("patrol")
def brain_patrol() -> None:
    """手动执行一次全局巡检"""
    import asyncio
    from aether.brain.master import MasterBrain

    brain = MasterBrain()

    async def _run():
        report = await brain.patrol()
        _print_patrol_report(report)

    try:
        asyncio.run(_run())
    except Exception as e:
        console.print(f"\n[bold red]巡检失败:[/bold red] {e}")
        raise typer.Exit(1)


@brain_app.command("status")
def brain_status() -> None:
    """查看最新巡检报告"""
    from aether.brain.patrol_store import PatrolStore

    store = PatrolStore()
    report = store.get_latest_report()
    if not report:
        console.print("[dim]暂无巡检报告，运行 `aether brain patrol`[/dim]")
        return

    console.print(f"[bold cyan]最新巡检报告[/bold cyan] ({report.created_at[:16]})\n")
    _print_patrol_report(report)


@brain_app.command("remind")
def brain_remind() -> None:
    """查看待处理提醒"""
    from aether.brain.patrol_store import PatrolStore

    store = PatrolStore()
    reminders = store.get_pending_reminders()

    if not reminders:
        console.print("[dim]暂无待处理提醒[/dim]")
        return

    console.print(f"[bold cyan]待处理提醒[/bold cyan] ({len(reminders)} 条)\n")
    for r in reminders:
        icon = {"critical": "[bold red]!!![/bold red]", "warning": "[yellow]!![/yellow]", "info": "[dim]i[/dim]"}.get(r.level, "")
        console.print(f"  {icon} [{r.id}] {r.title}")
        if r.detail:
            console.print(f"      {r.detail}")
        console.print()

    console.print("[dim]用 `aether brain dismiss <id>` 关闭提醒[/dim]")


@brain_app.command("dismiss")
def brain_dismiss(
    reminder_id: int = typer.Argument(..., help="提醒 ID"),
) -> None:
    """关闭提醒"""
    from aether.brain.patrol_store import PatrolStore

    store = PatrolStore()
    if store.dismiss_reminder(reminder_id):
        console.print(f"[green]已关闭提醒 #{reminder_id}[/green]")
    else:
        console.print(f"[bold red]提醒 #{reminder_id} 不存在[/bold red]")
        raise typer.Exit(1)


@brain_app.command("plan")
def brain_plan() -> None:
    """生成今日规划（LLM）"""
    import asyncio
    from aether.core.llm.factory import create_provider
    from aether.brain.master import MasterBrain

    llm = create_provider()
    brain = MasterBrain(llm=llm)

    console.print("[bold cyan]今日规划[/bold cyan]\n")
    console.print("[dim]正在分析全局数据...[/dim]\n")

    async def _run():
        plan = await brain.generate_daily_plan()
        console.print(plan)

    try:
        asyncio.run(_run())
    except Exception as e:
        console.print(f"\n[bold red]错误:[/bold red] {e}")
        raise typer.Exit(1)


@brain_app.command("start")
def brain_start(
    interval: int = typer.Option(60, "--interval", "-i", help="巡检间隔（分钟）"),
) -> None:
    """启动后台定时巡检"""
    import asyncio
    from aether.brain.master import MasterBrain
    from aether.brain.scheduler import create_patrol_scheduler

    brain = MasterBrain()
    scheduler = create_patrol_scheduler(brain, interval_minutes=interval)

    console.print(f"[bold cyan]主脑巡检[/bold cyan] 已启动")
    console.print(f"[dim]每 {interval} 分钟巡检一次，按 Ctrl+C 停止[/dim]\n")

    async def _run():
        await scheduler.start()
        try:
            while True:
                await asyncio.sleep(3600)
        except (KeyboardInterrupt, asyncio.CancelledError):
            await scheduler.stop()
            console.print("\n[dim]巡检已停止[/dim]")

    try:
        asyncio.run(_run())
    except KeyboardInterrupt:
        console.print("\n[dim]巡检已停止[/dim]")


def _print_patrol_report(report) -> None:
    """打印巡检报告"""
    okr = report.okr_status
    health = report.health_status
    kb = report.kb_status
    info = report.info_status
    tokens = report.token_stats

    # OKR
    if okr.get("total", 0) > 0:
        console.print("[bold]OKR:[/bold]")
        for obj in okr["objectives"]:
            bar = "█" * int(10 * obj["progress"] / 100) + "░" * (10 - int(10 * obj["progress"] / 100))
            console.print(f"  {obj['title']}  {bar} {obj['progress']:.0f}%")
            for kr in obj.get("krs", []):
                icon = "✅" if kr["status"] == "completed" else "⬜"
                console.print(f"    {icon} {kr['title']}: {kr['progress']}%")
    else:
        console.print("[dim]OKR: 暂无目标[/dim]")

    # 健康
    console.print(f"\n[bold]健康:[/bold]")
    today = health.get("today", {})
    if today:
        for metric, data in today.items():
            console.print(f"  {data['label']}: {data['value']}{data['unit']}")
    else:
        console.print("  今日暂无记录")

    # 知识库
    console.print(f"\n[bold]知识库:[/bold] {kb.get('doc_count', 0)} 文档, {kb.get('chunk_count', 0)} 文本块")

    # 信息
    console.print(f"[bold]信息:[/bold] {info.get('feed_count', 0)} 个源, {info.get('unread_count', 0)} 篇未读")

    # Token
    console.print(f"[bold]Token:[/bold] 今日 {tokens.get('today_tokens', 0):,} ({tokens.get('today_requests', 0)} 次请求)")

    # 提醒
    reminders = report.reminders
    if reminders:
        console.print(f"\n[bold]提醒:[/bold] {len(reminders)} 条")
        for r in reminders:
            icon = {"critical": "[bold red]!!![/bold red]", "warning": "[yellow]!![/yellow]", "info": "[dim]i[/dim]"}.get(r.get("level", "info"), "")
            console.print(f"  {icon} {r['title']}")

    # 摘要
    if report.summary:
        console.print(f"\n[dim]摘要: {report.summary}[/dim]")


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


# === 会话命令 ===

@sessions_app.command("list")
def sessions_list(
    limit: int = typer.Option(20, "--limit", "-n", help="显示数量"),
) -> None:
    """列出历史会话"""
    from aether.core.session import SessionManager

    sm = SessionManager()
    sessions = sm.list_sessions(limit=limit)

    if not sessions:
        console.print("[dim]没有历史会话[/dim]")
        return

    console.print(f"[bold cyan]历史会话[/bold cyan] (共 {sm.session_count()} 个)\n")
    for s in sessions:
        time_str = s.last_message_at[:16] if s.last_message_at else ""
        console.print(f"  [dim]{s.session_id}[/dim]  {s.first_message}")
        console.print(f"    {s.agent_name} | {s.message_count} 条消息 | {time_str}")
        console.print()


@sessions_app.command("delete")
def sessions_delete(
    session_id: str = typer.Argument(..., help="会话 ID"),
) -> None:
    """删除会话"""
    from aether.core.session import SessionManager

    sm = SessionManager()
    count = sm.delete_session(session_id)
    if count > 0:
        console.print(f"[green]已删除会话 {session_id} ({count} 条消息)[/green]")
    else:
        console.print(f"[bold red]会话 {session_id} 不存在[/bold red]")
        raise typer.Exit(1)


# === 插件命令 ===

@skill_app.command("list")
def skill_list() -> None:
    """列出已安装的 Skill"""
    from aether.modules.skill.loader import list_installed_skills

    skills = list_installed_skills()
    if not skills:
        console.print("[dim]暂无已安装的 Skill[/dim]")
        console.print("[dim]用 `aether skill install` 安装插件[/dim]")
        return

    console.print(f"[bold cyan]已安装 Skill[/bold cyan] (共 {len(skills)} 个)\n")
    for s in skills:
        type_label = {"tool": "工具", "agent": "角色", "workflow": "工作流"}.get(s.skill_type, s.skill_type)
        console.print(f"  [bold]{s.name}[/bold]  <{type_label}>")
        console.print(f"    {s.description}")
        if s.tools:
            console.print(f"    工具: {', '.join(t.name for t in s.tools)}")
        console.print()


@skill_app.command("install")
def skill_install(
    source: str = typer.Argument(..., help="Skill 文件路径或 URL"),
    name: str = typer.Option(None, "--name", "-n", help="自定义名称"),
) -> None:
    """安装 Skill"""
    from aether.modules.skill.loader import install_skill

    try:
        skill = install_skill(source, name)
        type_label = {"tool": "工具", "agent": "角色", "workflow": "工作流"}.get(skill.skill_type, skill.skill_type)
        console.print(f"[green]已安装[/green] {skill.name} ({type_label})")
        console.print(f"[dim]{skill.description}[/dim]")
    except FileNotFoundError as e:
        console.print(f"[bold red]错误:[/bold red] {e}")
        raise typer.Exit(1)
    except Exception as e:
        console.print(f"[bold red]安装失败:[/bold red] {e}")
        raise typer.Exit(1)


@skill_app.command("remove")
def skill_remove(
    name: str = typer.Argument(..., help="Skill 名称"),
) -> None:
    """卸载 Skill"""
    from aether.modules.skill.loader import uninstall_skill

    if uninstall_skill(name):
        console.print(f"[green]已卸载 Skill: {name}[/green]")
    else:
        console.print(f"[bold red]Skill {name} 不存在[/bold red]")
        raise typer.Exit(1)


@skill_app.command("info")
def skill_info(
    name: str = typer.Argument(..., help="Skill 名称"),
) -> None:
    """查看 Skill 详情"""
    from aether.modules.skill.loader import get_skill

    skill = get_skill(name)
    if not skill:
        console.print(f"[bold red]Skill {name} 不存在[/bold red]")
        raise typer.Exit(1)

    type_label = {"tool": "工具", "agent": "角色", "workflow": "工作流"}.get(skill.skill_type, skill.skill_type)
    console.print(f"[bold cyan]{skill.name}[/bold cyan]  <{type_label}>")
    console.print(f"  描述: {skill.description}")
    console.print(f"  版本: {skill.version}")
    if skill.author:
        console.print(f"  作者: {skill.author}")
    if skill.tools:
        console.print(f"\n  [bold]工具:[/bold]")
        for t in skill.tools:
            console.print(f"    - {t.name}: {t.description}")
            if t.func_path:
                console.print(f"      函数: {t.func_path}")
    if skill.system_prompt:
        preview = skill.system_prompt[:100] + ("..." if len(skill.system_prompt) > 100 else "")
        console.print(f"\n  [bold]System Prompt:[/bold]")
        console.print(f"    {preview}")
    if skill.schedule:
        console.print(f"\n  [bold]定时:[/bold] {skill.schedule}")
    console.print(f"\n  [dim]来源: {skill.source}[/dim]")


# === 邮件监控 ===

@email_app.command("list")
def email_list(
    limit: int = typer.Option(20, "--limit", "-n", help="显示数量"),
) -> None:
    """列出最近邮件"""
    from aether.modules.email.store import EmailStore

    store = EmailStore()
    mails = store.get_recent(limit=limit)

    if not mails:
        console.print("[dim]暂无邮件数据，先运行 [bold]aether email check[/bold] 检查新邮件[/dim]")
        return

    console.print(f"[bold]最近 {len(mails)} 封邮件:[/bold]\n")
    for m in mails:
        read_mark = " " if m["is_read"] else "[bold yellow]●[/bold yellow] "
        attach = " 📎" if m["has_attachment"] else ""
        console.print(f"  {read_mark}[bold]{m['subject'][:50]}[/bold]{attach}")
        console.print(f"    [dim]{m['sender']} · {m['received_at']}[/dim]")
        if m["body_preview"]:
            preview = m["body_preview"][:80].replace("\n", " ")
            console.print(f"    [dim]{preview}[/dim]")
        console.print()


@email_app.command("check")
def email_check() -> None:
    """检查新邮件"""
    from aether.config import settings
    from aether.modules.email.imap_client import IMAPEmailClient
    from aether.modules.email.store import EmailStore

    cfg = settings.email
    if not cfg.imap_host or not cfg.username:
        console.print("[bold red]错误:[/bold red] 请先配置邮件信息（.env 或 config.yaml）")
        console.print("  EMAIL_IMAP_HOST=imap.qq.com")
        console.print("  EMAIL_USERNAME=xxx@qq.com")
        console.print("  EMAIL_PASSWORD=xxx")
        raise typer.Exit(1)

    store = EmailStore()
    last_uid = store.get_last_uid()

    console.print(f"[dim]连接 {cfg.imap_host}...[/dim]")
    try:
        client = IMAPEmailClient(cfg.imap_host, cfg.imap_port, cfg.username, cfg.password, cfg.use_ssl)
        new_mails = client.check_new(since_uid=last_uid)
    except ConnectionError as e:
        console.print(f"[bold red]连接失败:[/bold red] {e}")
        raise typer.Exit(1)

    if not new_mails:
        console.print("[green]没有新邮件[/green]")
        return

    saved = store.save_batch(new_mails)
    console.print(f"[bold green]发现 {len(new_mails)} 封新邮件，已保存 {saved} 封[/bold green]\n")

    for m in new_mails[:10]:
        console.print(f"  [bold]{m.subject[:50]}[/bold]")
        console.print(f"    [dim]{m.sender} · {m.received_at}[/dim]")

    if len(new_mails) > 10:
        console.print(f"\n  [dim]...还有 {len(new_mails) - 10} 封[/dim]")


@email_app.command("unread")
def email_unread() -> None:
    """查看未读邮件"""
    from aether.modules.email.store import EmailStore

    store = EmailStore()
    mails = store.get_unread()

    if not mails:
        console.print("[green]没有未读邮件[/green]")
        return

    console.print(f"[bold]{len(mails)} 封未读邮件:[/bold]\n")
    for m in mails:
        console.print(f"  [bold yellow]●[/bold yellow] [bold]{m['subject'][:50]}[/bold]")
        console.print(f"    [dim]{m['sender']} · {m['received_at']}[/dim]")


@email_app.command("read")
def email_read(
    email_id: int = typer.Argument(..., help="邮件 ID"),
) -> None:
    """标记邮件已读"""
    from aether.modules.email.store import EmailStore

    store = EmailStore()
    if store.mark_read(email_id):
        console.print("[green]已标记为已读[/green]")
    else:
        console.print("[bold red]邮件不存在[/bold red]")
        raise typer.Exit(1)


# === 通知推送 ===

@notify_app.command("test")
def notify_test() -> None:
    """测试飞书推送"""
    from aether.config import settings

    webhook = settings.notify.feishu_webhook_url
    if not webhook:
        webhook = settings.feishu_webhook_url
    if not webhook:
        console.print("[bold red]错误:[/bold red] 请先配置飞书 Webhook URL")
        console.print("  在 .env 中设置 FEISHU_WEBHOOK_URL")
        console.print("  或在 config.yaml 中设置 notify.feishu_webhook_url")
        raise typer.Exit(1)

    async def _test():
        from aether.modules.notify.feishu import FeishuNotifier
        notifier = FeishuNotifier(webhook)
        ok = await notifier.send_markdown(
            "Aether 测试通知",
            "**Aether・以太全域主脑中枢** 连接成功\n\n这是一条测试消息。",
            color="green",
        )
        return ok

    ok = asyncio.run(_test())
    if ok:
        console.print("[bold green]飞书推送测试成功！请检查飞书群消息。[/bold green]")
    else:
        console.print("[bold red]飞书推送测试失败，请检查 Webhook URL。[/bold red]")
        raise typer.Exit(1)


@notify_app.command("send")
def notify_send(
    message: str = typer.Argument(..., help="消息内容"),
    title: str = typer.Option("Aether 通知", "--title", "-t", help="消息标题"),
) -> None:
    """发送飞书消息"""
    from aether.config import settings

    webhook = settings.notify.feishu_webhook_url
    if not webhook:
        webhook = settings.feishu_webhook_url
    if not webhook:
        console.print("[bold red]错误:[/bold red] 请先配置飞书 Webhook URL")
        raise typer.Exit(1)

    async def _send():
        from aether.modules.notify.feishu import FeishuNotifier
        notifier = FeishuNotifier(webhook)
        return await notifier.send_markdown(title, message)

    ok = asyncio.run(_send())
    if ok:
        console.print("[green]已发送[/green]")
    else:
        console.print("[bold red]发送失败[/bold red]")
        raise typer.Exit(1)


if __name__ == "__main__":
    app()
