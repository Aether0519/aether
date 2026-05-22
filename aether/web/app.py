"""Aether Web UI — FastAPI + HTMX + SSE"""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sse_starlette.sse import EventSourceResponse

from aether.core.llm.factory import create_provider
from aether.core.session import SessionManager
from aether.core.tools.search import web_search_tool, read_webpage_tool
from aether.modules.assistant.chat import AssistantAgent
from aether.modules.knowledge.store import KnowledgeStore
from aether.modules.info.feed import FeedStore

BASE_DIR = Path(__file__).parent
templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))

app = FastAPI(title="Aether", docs_url="/docs")


# === 页面路由 ===

@app.get("/", response_class=HTMLResponse)
async def index(request: Request):
    """欢迎页面"""
    return templates.TemplateResponse(request, "welcome.html")


@app.get("/chat", response_class=HTMLResponse)
async def chat_page(request: Request, session: str | None = None):
    """对话页面"""
    sm = SessionManager()
    sessions = sm.list_sessions(agent_name="assistant", limit=20)
    return templates.TemplateResponse(request, "chat.html", {
        "sessions": sessions,
        "current_session": session,
    })


@app.get("/knowledge", response_class=HTMLResponse)
async def knowledge_page(request: Request, para: str | None = None):
    """知识库页面"""
    store = KnowledgeStore()
    docs = store.list_documents(para_filter=para)
    # 统计各 PARA 分类数量
    all_docs = store.list_documents()
    para_counts = {"project": 0, "area": 0, "resource": 0, "archive": 0}
    for d in all_docs:
        cat = d.get("para_category", "resource")
        if cat in para_counts:
            para_counts[cat] += 1
    return templates.TemplateResponse(request, "knowledge.html", {
        "docs": docs,
        "current_para": para,
        "doc_count": store.doc_count,
        "chunk_count": store.chunk_count,
        "para_counts": para_counts,
    })


@app.get("/info", response_class=HTMLResponse)
async def info_page(request: Request):
    """信息研判页面"""
    store = FeedStore()
    feeds = store.list_feeds()
    articles = store.get_unread_articles(limit=30)
    return templates.TemplateResponse(request, "info.html", {
        "feeds": feeds,
        "articles": articles,
    })


@app.get("/sessions", response_class=HTMLResponse)
async def sessions_page(request: Request):
    """会话历史页面"""
    sm = SessionManager()
    sessions = sm.list_sessions(limit=50)
    return templates.TemplateResponse(request, "sessions.html", {
        "sessions": sessions,
    })


@app.get("/okr", response_class=HTMLResponse)
async def okr_page(request: Request):
    """OKR 目标管理页面"""
    from aether.modules.okr.store import OKRStore
    store = OKRStore()
    objectives = store.list_objectives()
    okr_data = []
    for obj in objectives:
        krs = store.list_key_results(obj.id)
        progress = store.get_progress(obj.id)
        okr_data.append({"objective": obj, "key_results": krs, "progress": progress})
    return templates.TemplateResponse(request, "okr.html", {
        "okr_data": okr_data,
    })


@app.get("/health", response_class=HTMLResponse)
async def health_page(request: Request):
    """健康管理页面"""
    from aether.modules.health.store import HealthStore, METRIC_TYPES
    store = HealthStore()
    summary = store.get_summary(days=7)
    today_records = store.get_today()
    recent = store.get_range(days=3)
    return templates.TemplateResponse(request, "health.html", {
        "summary": summary,
        "today_records": today_records,
        "recent": recent,
        "metric_types": METRIC_TYPES,
    })


@app.get("/review", response_class=HTMLResponse)
async def review_page(request: Request):
    """复盘与自我迭代页面"""
    from aether.modules.review.store import MetricsStore
    store = MetricsStore()
    cmd_stats = store.get_command_stats(days=7)
    feature_stats = store.get_feature_stats(days=7)
    error_stats = store.get_error_stats(days=7)
    search_stats = store.get_search_stats(days=7)
    token_summary = store.get_token_summary(days=7)
    daily_activity = store.get_daily_activity(days=7)
    return templates.TemplateResponse(request, "review.html", {
        "cmd_stats": cmd_stats,
        "feature_stats": feature_stats,
        "error_stats": error_stats,
        "search_stats": search_stats,
        "token_summary": token_summary,
        "daily_activity": daily_activity,
    })


@app.get("/brain", response_class=HTMLResponse)
async def brain_page(request: Request):
    """主脑仪表盘页面"""
    from aether.brain.patrol_store import PatrolStore
    store = PatrolStore()
    report = store.get_latest_report()
    reminders = store.get_pending_reminders()
    return templates.TemplateResponse(request, "brain.html", {
        "report": report,
        "reminders": reminders,
    })


# === API 路由 ===

@app.get("/api/chat/stream")
async def chat_stream_get(message: str, session_id: str | None = None):
    """SSE 流式对话（GET，兼容 EventSource）"""
    if not message.strip():
        return {"error": "消息不能为空"}

    async def event_generator():
        agent = AssistantAgent(create_provider(), session_id=session_id or None)
        agent.register_tool(web_search_tool)
        agent.register_tool(read_webpage_tool)

        # 发送 session_id
        yield {"event": "session", "data": json.dumps({"session_id": agent._session_id})}

        full_response = ""
        async for chunk in agent.think_stream_with_tools(message):
            full_response += chunk
            yield {"event": "token", "data": chunk}

        yield {"event": "done", "data": ""}

    return EventSourceResponse(event_generator())


@app.get("/api/chat/history/{session_id}")
async def chat_history(session_id: str):
    """获取会话历史"""
    sm = SessionManager()
    messages = sm.load_messages(session_id, "assistant", limit=50)
    return {"messages": messages}


@app.post("/api/chat/delete/{session_id}")
async def chat_delete(session_id: str):
    """删除会话"""
    sm = SessionManager()
    count = sm.delete_session(session_id)
    return {"deleted": count}


@app.get("/api/knowledge/search")
async def knowledge_search(q: str, para: str | None = None, top_k: int = 5):
    """知识库搜索"""
    store = KnowledgeStore()
    results = store.search(q, top_k=top_k, para_filter=para)
    return {"results": [
        {
            "content": r.content[:200],
            "source": r.source,
            "doc_title": r.doc_title,
            "para_category": r.para_category,
            "score": r.score,
        }
        for r in results
    ]}


@app.get("/api/knowledge/document/{doc_id}")
async def knowledge_document(doc_id: int):
    """获取文档完整内容"""
    store = KnowledgeStore()
    doc = store.get_document_chunks(doc_id)
    if not doc:
        return {"error": "文档不存在"}
    return doc


@app.post("/api/knowledge/delete/{doc_id}")
async def knowledge_delete(doc_id: int):
    """删除知识库文档"""
    store = KnowledgeStore()
    ok = store.delete_document(doc_id)
    return {"success": ok}


@app.post("/api/knowledge/move/{doc_id}")
async def knowledge_move(doc_id: int, request: Request):
    """移动文档 PARA 分类"""
    body = await request.json()
    store = KnowledgeStore()
    ok = store.move_to_para(doc_id, body.get("para", "resource"))
    return {"success": ok}


@app.get("/api/info/feeds")
async def info_feeds():
    """列出 RSS 源"""
    store = FeedStore()
    feeds = store.list_feeds()
    return {"feeds": [
        {"id": f.id, "title": f.title, "url": f.url, "category": f.category}
        for f in feeds
    ]}


@app.post("/api/info/add")
async def info_add(request: Request):
    """添加 RSS 源"""
    body = await request.json()
    from aether.modules.info.feed import FeedStore, fetch_feed
    store = FeedStore()
    try:
        info = await fetch_feed(body["url"])
        feed_id = store.add_feed(body["url"], title=info["title"], category=body.get("category", "general"))
        return {"success": True, "id": feed_id, "title": info["title"]}
    except Exception as e:
        return {"success": False, "error": str(e)}


@app.post("/api/info/remove/{feed_id}")
async def info_remove(feed_id: int):
    """删除 RSS 源"""
    store = FeedStore()
    ok = store.remove_feed(feed_id)
    return {"success": ok}


@app.post("/api/info/refresh")
async def info_refresh():
    """刷新所有 RSS 源"""
    from aether.modules.info.feed import FeedStore, fetch_feed
    store = FeedStore()
    feeds = store.list_feeds()
    total_new = 0
    for feed in feeds:
        try:
            info = await fetch_feed(feed.url)
            for entry in info.get("entries", []):
                if store.add_article(
                    feed.id, entry.get("title", ""), entry.get("url", ""),
                    entry.get("summary", ""), published_at=entry.get("published", "")
                ):
                    total_new += 1
        except Exception:
            continue
    return {"success": True, "new_articles": total_new}


@app.post("/api/info/summary")
async def info_summary_endpoint():
    """生成信息摘要（SSE 流式）"""
    store = FeedStore()
    articles = store.get_today_articles() or store.get_unread_articles(limit=30)
    if not articles:
        async def empty_generator():
            yield {"event": "token", "data": "暂无文章"}
            yield {"event": "done", "data": ""}
        return EventSourceResponse(empty_generator())

    async def event_generator():
        from aether.core.llm.base import Message
        llm = create_provider()
        # 构建文章列表
        article_texts = []
        for i, a in enumerate(articles[:30], 1):
            text = a.summary or a.content or "(无摘要)"
            if len(text) > 500:
                text = text[:500] + "..."
            article_texts.append(f"{i}. [{a.title}]({a.url})\n{text}")
        articles_block = "\n\n".join(article_texts)
        messages = [
            Message(role="system", content=(
                "你是 Aether 信息研判助手。请对以下今日信息进行结构化摘要。\n"
                "要求：\n1. 按主题/行业分类归纳\n2. 每类提取 2-3 个关键要点\n"
                "3. 标注重要程度（高/中/低）\n4. 最后给出总体趋势判断\n"
                "用中文回复，使用 Markdown 格式。"
            )),
            Message(role="user", content=f"今日共 {len(articles)} 篇文章：\n\n{articles_block}"),
        ]
        async for chunk in llm.chat_stream(messages, max_tokens=2000):
            yield {"event": "token", "data": chunk}
        yield {"event": "done", "data": ""}

    return EventSourceResponse(event_generator())


# === OKR API ===

@app.post("/api/okr/objective")
async def okr_add_objective(request: Request):
    """创建 OKR 目标"""
    body = await request.json()
    from aether.modules.okr.store import OKRStore
    store = OKRStore()
    obj_id = store.add_objective(body["title"], deadline=body.get("deadline"))
    return {"success": True, "id": obj_id}


@app.post("/api/okr/objective/{obj_id}/delete")
async def okr_delete_objective(obj_id: int):
    """删除 OKR 目标"""
    from aether.modules.okr.store import OKRStore
    store = OKRStore()
    ok = store.delete_objective(obj_id)
    return {"success": ok}


@app.post("/api/okr/objective/{obj_id}/kr")
async def okr_add_kr(obj_id: int, request: Request):
    """添加关键结果"""
    body = await request.json()
    from aether.modules.okr.store import OKRStore
    store = OKRStore()
    kr_id = store.add_key_result(obj_id, body["title"], deadline=body.get("deadline"))
    return {"success": True, "id": kr_id}


@app.post("/api/okr/kr/{kr_id}/update")
async def okr_update_kr(kr_id: int, request: Request):
    """更新关键结果进度"""
    body = await request.json()
    from aether.modules.okr.store import OKRStore
    store = OKRStore()
    progress = max(0, min(100, body.get("progress", 0)))
    status = "completed" if progress >= 100 else "active"
    ok = store.update_key_result(kr_id, progress=progress, status=status)
    return {"success": ok, "progress": progress, "status": status}


@app.post("/api/okr/kr/{kr_id}/delete")
async def okr_delete_kr(kr_id: int):
    """删除关键结果"""
    from aether.modules.okr.store import OKRStore
    store = OKRStore()
    ok = store.delete_key_result(kr_id)
    return {"success": ok}


# === 健康 API ===

@app.post("/api/health/log")
async def health_log_endpoint(request: Request):
    """记录健康数据"""
    body = await request.json()
    from aether.modules.health.store import HealthStore, METRIC_TYPES
    metric = body.get("metric")
    if metric not in METRIC_TYPES:
        return {"success": False, "error": f"不支持的指标: {metric}"}
    store = HealthStore()
    record_id = store.log(
        metric,
        body["value"],
        note=body.get("note", ""),
        date=body.get("date"),
    )
    return {"success": True, "id": record_id}


@app.get("/api/health/trend")
async def health_trend_endpoint(metric: str, days: int = 14):
    """获取健康指标趋势"""
    from aether.modules.health.store import HealthStore
    store = HealthStore()
    trend = store.get_trend(metric, days=days)
    return {"trend": trend}


@app.get("/api/health/summary")
async def health_summary_endpoint(days: int = 7):
    """获取健康数据摘要"""
    from aether.modules.health.store import HealthStore
    store = HealthStore()
    summary = store.get_summary(days=days)
    return {"summary": summary}


@app.post("/api/health/delete/{record_id}")
async def health_delete_endpoint(record_id: int):
    """删除健康记录"""
    from aether.modules.health.store import HealthStore
    store = HealthStore()
    ok = store.delete_record(record_id)
    return {"success": ok}


# === 复盘 API ===

@app.get("/api/review/stats")
async def review_stats_endpoint(days: int = 7):
    """获取使用统计"""
    from aether.modules.review.store import MetricsStore
    store = MetricsStore()
    return {
        "command_stats": store.get_command_stats(days=days),
        "feature_stats": store.get_feature_stats(days=days),
        "error_stats": store.get_error_stats(days=days),
        "search_stats": store.get_search_stats(days=days),
        "token_summary": store.get_token_summary(days=days),
        "daily_activity": store.get_daily_activity(days=days),
    }


@app.post("/api/review/generate")
async def review_generate_endpoint():
    """生成复盘报告（SSE 流式）"""
    from aether.modules.review.store import MetricsStore
    from aether.modules.review.analyzer import build_review_prompt
    from aether.core.llm.base import Message
    store = MetricsStore()
    stats = {
        "command_stats": store.get_command_stats(days=7),
        "feature_stats": store.get_feature_stats(days=7),
        "error_stats": store.get_error_stats(days=7),
        "search_stats": store.get_search_stats(days=7),
        "token_summary": store.get_token_summary(days=7),
        "daily_activity": store.get_daily_activity(days=7),
    }

    async def event_generator():
        llm = create_provider()
        prompt = build_review_prompt(stats)
        messages = [Message(role="user", content=prompt)]
        async for chunk in llm.chat_stream(messages):
            yield {"event": "token", "data": chunk}
        yield {"event": "done", "data": ""}

    return EventSourceResponse(event_generator())


@app.post("/api/review/suggest")
async def review_suggest_endpoint():
    """生成优化建议（SSE 流式）"""
    from aether.modules.review.store import MetricsStore
    from aether.modules.review.analyzer import build_suggest_prompt
    from aether.core.llm.base import Message
    store = MetricsStore()
    stats = {
        "command_stats": store.get_command_stats(days=7),
        "feature_stats": store.get_feature_stats(days=7),
        "error_stats": store.get_error_stats(days=7),
    }

    async def event_generator():
        llm = create_provider()
        prompt = build_suggest_prompt(stats)
        messages = [Message(role="user", content=prompt)]
        async for chunk in llm.chat_stream(messages):
            yield {"event": "token", "data": chunk}
        yield {"event": "done", "data": ""}

    return EventSourceResponse(event_generator())


# === 主脑 API ===

@app.post("/api/brain/patrol")
async def brain_patrol_endpoint():
    """执行巡检"""
    from aether.brain.master import MasterBrain
    brain = MasterBrain()
    report = await brain.patrol()
    return {
        "success": True,
        "report": {
            "okr_status": report.okr_status,
            "health_status": report.health_status,
            "kb_status": report.kb_status,
            "info_status": report.info_status,
            "token_stats": report.token_stats,
            "reminders": report.reminders,
            "summary": report.summary,
            "created_at": report.created_at,
        },
    }


@app.get("/api/brain/report")
async def brain_report_endpoint():
    """获取最新巡检报告"""
    from aether.brain.patrol_store import PatrolStore
    store = PatrolStore()
    report = store.get_latest_report()
    if not report:
        return {"report": None}
    return {
        "report": {
            "okr_status": report.okr_status,
            "health_status": report.health_status,
            "kb_status": report.kb_status,
            "info_status": report.info_status,
            "token_stats": report.token_stats,
            "reminders": report.reminders,
            "summary": report.summary,
            "created_at": report.created_at,
        },
    }


@app.get("/api/brain/reminders")
async def brain_reminders_endpoint():
    """获取待处理提醒"""
    from aether.brain.patrol_store import PatrolStore
    store = PatrolStore()
    reminders = store.get_pending_reminders()
    return {
        "reminders": [
            {"id": r.id, "level": r.level, "title": r.title, "detail": r.detail, "source": r.source, "created_at": r.created_at}
            for r in reminders
        ]
    }


@app.post("/api/brain/dismiss/{reminder_id}")
async def brain_dismiss_endpoint(reminder_id: int):
    """关闭提醒"""
    from aether.brain.patrol_store import PatrolStore
    store = PatrolStore()
    ok = store.dismiss_reminder(reminder_id)
    return {"success": ok}


@app.post("/api/brain/plan")
async def brain_plan_endpoint():
    """生成今日规划（SSE 流式）"""
    from aether.brain.master import MasterBrain
    from aether.core.llm.base import Message

    async def event_generator():
        llm = create_provider()
        brain = MasterBrain(llm=llm)
        prompt = brain._build_plan_prompt()
        messages = [Message(role="user", content=prompt)]
        async for chunk in llm.chat_stream(messages):
            yield {"event": "token", "data": chunk}
        yield {"event": "done", "data": ""}

    return EventSourceResponse(event_generator())


# === 设置页面 ===

@app.get("/settings", response_class=HTMLResponse)
async def settings_page(request: Request):
    """模型设置页面"""
    from aether.modules.settings.store import LLMProviderStore
    store = LLMProviderStore()
    providers = store.list_all()
    return templates.TemplateResponse(request, "settings.html", {
        "providers": providers,
    })


# === 设置 API ===

@app.get("/api/settings/providers")
async def settings_providers():
    """列出所有 provider"""
    from aether.modules.settings.store import LLMProviderStore
    store = LLMProviderStore()
    providers = store.list_all()
    return {"providers": [
        {"id": p.id, "name": p.name, "api_key": p.api_key[:8] + "***" if len(p.api_key) > 8 else "***",
         "api_base": p.api_base, "model": p.model, "is_active": p.is_active, "created_at": p.created_at}
        for p in providers
    ]}


@app.post("/api/settings/provider")
async def settings_add_provider(request: Request):
    """添加 provider"""
    body = await request.json()
    name = body.get("name", "").strip()
    api_key = body.get("api_key", "").strip()
    api_base = body.get("api_base", "").strip()
    model = body.get("model", "").strip()
    if not all([name, api_key, api_base, model]):
        return {"success": False, "error": "所有字段必填"}
    from aether.modules.settings.store import LLMProviderStore
    store = LLMProviderStore()
    provider_id = store.add(name, api_key, api_base, model, set_active=body.get("set_active", False))
    return {"success": True, "id": provider_id}


@app.put("/api/settings/provider/{provider_id}")
async def settings_update_provider(provider_id: int, request: Request):
    """更新 provider"""
    body = await request.json()
    from aether.modules.settings.store import LLMProviderStore
    store = LLMProviderStore()
    existing = store.get(provider_id)
    if not existing:
        return {"success": False, "error": "Provider 不存在"}
    name = body.get("name", existing.name).strip()
    api_key = body.get("api_key", existing.api_key).strip()
    api_base = body.get("api_base", existing.api_base).strip()
    model = body.get("model", existing.model).strip()
    ok = store.update(provider_id, name, api_key, api_base, model)
    return {"success": ok}


@app.delete("/api/settings/provider/{provider_id}")
async def settings_delete_provider(provider_id: int):
    """删除 provider"""
    from aether.modules.settings.store import LLMProviderStore
    store = LLMProviderStore()
    ok = store.delete(provider_id)
    if not ok:
        return {"success": False, "error": "不能删除当前活跃的 provider"}
    return {"success": True}


@app.post("/api/settings/provider/{provider_id}/activate")
async def settings_activate_provider(provider_id: int):
    """设为活跃 provider"""
    from aether.modules.settings.store import LLMProviderStore
    store = LLMProviderStore()
    ok = store.set_active(provider_id)
    return {"success": ok}


@app.post("/api/settings/provider/{provider_id}/test")
async def settings_test_provider(provider_id: int):
    """测试 provider 连接"""
    from aether.modules.settings.store import LLMProviderStore
    from aether.core.llm.openai_compat import test_provider_connection
    store = LLMProviderStore()
    p = store.get(provider_id)
    if not p:
        return {"success": False, "error": "Provider 不存在"}
    result = await test_provider_connection(p.api_key, p.api_base, p.model)
    return result


# === 日历页面 ===

@app.get("/calendar", response_class=HTMLResponse)
async def calendar_page(request: Request):
    """日历视图页面"""
    return templates.TemplateResponse(request, "calendar.html")


@app.get("/api/calendar/events")
async def calendar_events(year: int, month: int):
    """获取指定月份的日历事件"""
    import sqlite3
    from aether.config import AETHER_HOME
    from datetime import date

    events: list[dict] = []

    # 月份起止日期
    start_date = f"{year}-{month:02d}-01"
    if month == 12:
        end_date = f"{year + 1}-01-01"
    else:
        end_date = f"{year}-{month + 1:02d}-01"

    # OKR 截止日
    try:
        okr_db = AETHER_HOME / "data" / "db" / "okr.db"
        if okr_db.exists():
            conn = sqlite3.connect(okr_db)
            conn.row_factory = sqlite3.Row
            rows = conn.execute(
                "SELECT title, deadline FROM objectives WHERE deadline >= ? AND deadline < ? AND deadline != ''",
                (start_date, end_date),
            ).fetchall()
            for r in rows:
                events.append({"date": r["deadline"], "type": "okr", "title": r["title"], "icon": "&#x1f3af;"})
            rows = conn.execute(
                "SELECT kr.title, kr.deadline FROM key_results kr WHERE kr.deadline >= ? AND kr.deadline < ? AND kr.deadline != ''",
                (start_date, end_date),
            ).fetchall()
            for r in rows:
                events.append({"date": r["deadline"], "type": "okr", "title": r["title"], "icon": "&#x1f4cb;"})
            conn.close()
    except Exception:
        pass

    # 健康记录
    try:
        health_db = AETHER_HOME / "data" / "db" / "health.db"
        if health_db.exists():
            conn = sqlite3.connect(health_db)
            conn.row_factory = sqlite3.Row
            rows = conn.execute(
                "SELECT DISTINCT record_date FROM health_records WHERE record_date >= ? AND record_date < ?",
                (start_date, end_date),
            ).fetchall()
            for r in rows:
                events.append({"date": r["record_date"], "type": "health", "title": "健康记录", "icon": "&#x1fac0;"})
            conn.close()
    except Exception:
        pass

    # 巡检报告
    try:
        patrol_db = AETHER_HOME / "data" / "db" / "patrol.db"
        if patrol_db.exists():
            conn = sqlite3.connect(patrol_db)
            conn.row_factory = sqlite3.Row
            rows = conn.execute(
                "SELECT created_at FROM patrol_reports WHERE created_at >= ? AND created_at < ?",
                (start_date, end_date),
            ).fetchall()
            for r in rows:
                d = r["created_at"][:10] if r["created_at"] else ""
                if d:
                    events.append({"date": d, "type": "patrol", "title": "巡检报告", "icon": "&#x1f50d;"})
            conn.close()
    except Exception:
        pass

    # 邮件
    try:
        email_db = AETHER_HOME / "data" / "db" / "email.db"
        if email_db.exists():
            conn = sqlite3.connect(email_db)
            conn.row_factory = sqlite3.Row
            rows = conn.execute(
                "SELECT subject, received_at FROM emails WHERE received_at >= ? AND received_at < ?",
                (start_date, end_date),
            ).fetchall()
            for r in rows:
                d = r["received_at"][:10] if r["received_at"] else ""
                if d:
                    events.append({"date": d, "type": "email", "title": r["subject"][:30], "icon": "&#x2709;"})
            conn.close()
    except Exception:
        pass

    return {"events": events}
