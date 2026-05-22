"""MasterBrain 主脑 — 全局巡检 + 规划 + 提醒"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from loguru import logger

from aether.brain.patrol_store import PatrolReport, Reminder, PatrolStore


class MasterBrain:
    """主脑：定时巡检所有模块，生成全局状态报告和提醒"""

    def __init__(self, llm: Any = None):
        self.llm = llm
        self.store = PatrolStore()

    async def patrol(self, notify: bool = True) -> PatrolReport:
        """执行一次全局巡检

        Args:
            notify: 是否推送飞书通知（仅在有 warning/critical 提醒时）
        """
        logger.info("[主脑] 开始巡检...")

        okr_status = self._collect_okr()
        health_status = self._collect_health()
        kb_status = self._collect_knowledge()
        info_status = self._collect_info()
        token_stats = self._collect_tokens()
        session_stats = self._collect_sessions()
        email_status = self._collect_emails()

        # 生成提醒
        reminders_data = self._check_all_reminders(okr_status, health_status, info_status)

        # 邮件提醒
        new_email_count = email_status.get("new_count", 0)
        if new_email_count > 0:
            reminders_data.append({
                "level": "info",
                "title": f"新邮件: {new_email_count} 封",
                "detail": "有新邮件到达",
                "source": "email",
            })

        # 保存提醒到 DB
        for r in reminders_data:
            reminder = Reminder(
                level=r.get("level", "info"),
                title=r.get("title", ""),
                detail=r.get("detail", ""),
                source=r.get("source", ""),
            )
            self.store.save_reminder(reminder)

        # 生成摘要
        summary = self._build_summary(okr_status, health_status, kb_status, info_status, token_stats, reminders_data)

        report = PatrolReport(
            okr_status=okr_status,
            health_status=health_status,
            kb_status=kb_status,
            info_status=info_status,
            token_stats=token_stats,
            session_stats=session_stats,
            reminders=reminders_data,
            summary=summary,
        )

        report_id = self.store.save_report(report)
        report.id = report_id
        logger.info(f"[主脑] 巡检完成，发现 {len(reminders_data)} 条提醒")

        # 推送飞书通知（有 warning/critical 提醒时）
        if notify:
            critical_or_warning = [r for r in reminders_data if r.get("level") in ("critical", "warning")]
            if critical_or_warning:
                await self._notify_feishu(report, critical_or_warning)

        return report

    def _collect_okr(self) -> dict:
        """采集 OKR 数据"""
        try:
            from aether.modules.okr.store import OKRStore
            store = OKRStore()
            objectives = store.list_objectives(status="active")
            results = []
            for obj in objectives:
                krs = store.list_key_results(obj.id)
                progress = store.get_progress(obj.id)
                results.append({
                    "id": obj.id,
                    "title": obj.title,
                    "deadline": obj.deadline,
                    "progress": progress["avg_progress"],
                    "kr_total": progress["total"],
                    "kr_completed": progress["completed"],
                    "krs": [
                        {"id": kr.id, "title": kr.title, "progress": kr.progress, "status": kr.status, "deadline": kr.deadline}
                        for kr in krs
                    ],
                })
            return {"objectives": results, "total": len(results)}
        except Exception as e:
            logger.warning(f"OKR 数据采集失败: {e}")
            return {"objectives": [], "total": 0, "error": str(e)}

    def _collect_health(self) -> dict:
        """采集健康数据"""
        try:
            from aether.modules.health.store import HealthStore, METRIC_TYPES
            store = HealthStore()
            summary = store.get_summary(days=7)
            today = store.get_today()
            today_metrics = {}
            for r in today:
                info = METRIC_TYPES.get(r.metric, {})
                today_metrics[r.metric] = {"value": r.value, "unit": info.get("unit", ""), "label": info.get("label", r.metric)}

            return {
                "summary": {k: {"avg": v["avg"], "latest": v["latest"], "unit": v["unit"], "label": v["label"], "good_range": v["good_range"]} for k, v in summary.items()},
                "today": today_metrics,
                "recorded_today": len(today),
            }
        except Exception as e:
            logger.warning(f"健康数据采集失败: {e}")
            return {"summary": {}, "today": {}, "error": str(e)}

    def _collect_knowledge(self) -> dict:
        """采集知识库数据"""
        try:
            from aether.modules.knowledge.store import KnowledgeStore
            store = KnowledgeStore()
            docs = store.list_documents()
            by_para = {}
            for doc in docs:
                cat = doc.get("para_category", "resource")
                by_para[cat] = by_para.get(cat, 0) + 1
            return {"doc_count": store.doc_count, "chunk_count": store.chunk_count, "by_para": by_para}
        except Exception as e:
            logger.warning(f"知识库数据采集失败: {e}")
            return {"doc_count": 0, "chunk_count": 0, "error": str(e)}

    def _collect_info(self) -> dict:
        """采集信息研判数据"""
        try:
            from aether.modules.info.feed import FeedStore
            store = FeedStore()
            feeds = store.list_feeds()
            unread = store.get_unread_articles(limit=100)
            return {
                "feed_count": len(feeds),
                "unread_count": len(unread),
                "total_articles": store.article_count(),
            }
        except Exception as e:
            logger.warning(f"信息数据采集失败: {e}")
            return {"feed_count": 0, "unread_count": 0, "error": str(e)}

    def _collect_tokens(self) -> dict:
        """采集 Token 消耗数据"""
        try:
            from aether.core.llm.token import token_tracker
            today = token_tracker.get_daily_stats()
            month = token_tracker.get_monthly_stats()
            return {
                "today_tokens": today["total_tokens"],
                "today_requests": today["request_count"],
                "month_tokens": month["total_tokens"],
                "month_requests": month["request_count"],
            }
        except Exception as e:
            logger.warning(f"Token 数据采集失败: {e}")
            return {"today_tokens": 0, "today_requests": 0, "error": str(e)}

    def _collect_sessions(self) -> dict:
        """采集会话数据"""
        try:
            from aether.core.session import SessionManager
            sm = SessionManager()
            recent = sm.list_sessions(limit=10)
            return {
                "total": sm.session_count(),
                "recent_count": len(recent),
            }
        except Exception as e:
            logger.warning(f"会话数据采集失败: {e}")
            return {"total": 0, "error": str(e)}

    def _collect_emails(self) -> dict:
        """采集邮件数据（检查新邮件并保存）"""
        try:
            from aether.config import settings
            from aether.modules.email.store import EmailStore

            cfg = settings.email
            if not cfg.imap_host or not cfg.username:
                return {"total": 0, "unread": 0, "new_count": 0, "skipped": True}

            store = EmailStore()
            last_uid = store.get_last_uid()

            # 检查新邮件
            try:
                from aether.modules.email.imap_client import IMAPEmailClient
                client = IMAPEmailClient(cfg.imap_host, cfg.imap_port, cfg.username, cfg.password, cfg.use_ssl)
                new_mails = client.check_new(since_uid=last_uid)
                saved = store.save_batch(new_mails) if new_mails else 0
            except Exception as e:
                logger.warning(f"邮件检查失败: {e}")
                new_mails = []
                saved = 0

            return {
                "total": store.get_count(),
                "unread": store.get_unread_count(),
                "new_count": saved,
            }
        except Exception as e:
            logger.warning(f"邮件数据采集失败: {e}")
            return {"total": 0, "unread": 0, "new_count": 0, "error": str(e)}

    async def _notify_feishu(self, report: PatrolReport, alerts: list[dict]) -> None:
        """推送巡检结果到飞书"""
        try:
            from aether.config import settings
            from aether.modules.notify.feishu import FeishuNotifier

            webhook = settings.notify.feishu_webhook_url
            if not webhook:
                webhook = settings.feishu_webhook_url
            if not webhook:
                return

            notifier = FeishuNotifier(webhook)

            # 构建提醒内容
            alert_lines = []
            for a in alerts:
                icon = "🔴" if a.get("level") == "critical" else "🟡"
                alert_lines.append(f"{icon} **{a['title']}**\n{a.get('detail', '')}")

            alert_text = "\n\n".join(alert_lines)

            # 摘要
            summary = report.summary

            content = f"**巡检摘要**\n{summary}\n\n---\n\n**提醒事项**\n{alert_text}"

            color = "red" if any(a.get("level") == "critical" for a in alerts) else "orange"
            await notifier.send_markdown("Aether 主脑巡检", content, color=color)
            logger.info("[主脑] 飞书通知已推送")
        except Exception as e:
            logger.warning(f"飞书通知推送失败: {e}")

    def _check_all_reminders(self, okr: dict, health: dict, info: dict) -> list[dict]:
        """检查所有需要提醒的事项"""
        reminders = []

        # OKR 提醒：即将到期的 KR
        for obj in okr.get("objectives", []):
            for kr in obj.get("krs", []):
                if kr["status"] == "completed":
                    continue
                if kr.get("deadline"):
                    try:
                        deadline = datetime.strptime(kr["deadline"], "%Y-%m-%d")
                        days_left = (deadline - datetime.now()).days
                        if days_left < 0:
                            reminders.append({
                                "level": "critical",
                                "title": f"KR 已逾期: {kr['title']}",
                                "detail": f"目标「{obj['title']}」的关键结果已逾期 {abs(days_left)} 天",
                                "source": "okr",
                            })
                        elif days_left <= 3:
                            reminders.append({
                                "level": "warning",
                                "title": f"KR 即将到期: {kr['title']}",
                                "detail": f"目标「{obj['title']}」的关键结果还有 {days_left} 天到期，当前进度 {kr['progress']}%",
                                "source": "okr",
                            })
                    except ValueError:
                        pass

                # 进度过低提醒
                if kr["progress"] < 30 and kr["status"] == "active":
                    reminders.append({
                        "level": "info",
                        "title": f"KR 进度过低: {kr['title']}",
                        "detail": f"当前进度仅 {kr['progress']}%，建议关注",
                        "source": "okr",
                    })

        # 健康提醒：今日未记录
        today_metrics = health.get("today", {})
        if "sleep" not in today_metrics:
            hour = datetime.now().hour
            if hour >= 10:
                reminders.append({
                    "level": "info",
                    "title": "今日未记录睡眠",
                    "detail": "记得记录昨晚的睡眠时间",
                    "source": "health",
                })
        if "exercise" not in today_metrics:
            hour = datetime.now().hour
            if hour >= 18:
                reminders.append({
                    "level": "info",
                    "title": "今日未记录运动",
                    "detail": "记得记录今天的运动情况",
                    "source": "health",
                })

        # 健康提醒：指标异常
        health_summary = health.get("summary", {})
        for metric, data in health_summary.items():
            good = data.get("good_range")
            if good and data["avg"] < good[0]:
                reminders.append({
                    "level": "warning",
                    "title": f"{data['label']}偏低",
                    "detail": f"近 7 天平均 {data['avg']}{data['unit']}，建议范围 {good[0]}-{good[1]}{data['unit']}",
                    "source": "health",
                })
            elif good and good[1] and data["avg"] > good[1]:
                reminders.append({
                    "level": "warning",
                    "title": f"{data['label']}偏高",
                    "detail": f"近 7 天平均 {data['avg']}{data['unit']}，建议范围 {good[0]}-{good[1]}{data['unit']}",
                    "source": "health",
                })

        # 信息提醒：未读文章过多
        unread = info.get("unread_count", 0)
        if unread > 20:
            reminders.append({
                "level": "info",
                "title": f"未读文章积压: {unread} 篇",
                "detail": "建议抽时间阅读或清理",
                "source": "info",
            })

        return reminders

    def _build_summary(self, okr, health, kb, info, tokens, reminders) -> str:
        """构建巡检摘要"""
        parts = []

        # OKR
        obj_count = okr.get("total", 0)
        if obj_count > 0:
            avg_progress = sum(o["progress"] for o in okr["objectives"]) / obj_count
            parts.append(f"OKR: {obj_count} 个目标，平均进度 {avg_progress:.0f}%")
        else:
            parts.append("OKR: 暂无目标")

        # 健康
        today_count = health.get("recorded_today", 0)
        parts.append(f"健康: 今日 {today_count} 条记录")

        # 知识库
        parts.append(f"知识库: {kb.get('doc_count', 0)} 文档, {kb.get('chunk_count', 0)} 文本块")

        # 信息
        parts.append(f"信息: {info.get('unread_count', 0)} 篇未读")

        # Token
        parts.append(f"Token: 今日 {tokens.get('today_tokens', 0):,}")

        # 提醒
        critical = sum(1 for r in reminders if r.get("level") == "critical")
        warning = sum(1 for r in reminders if r.get("level") == "warning")
        if critical > 0:
            parts.append(f"[!] {critical} 条紧急提醒")
        elif warning > 0:
            parts.append(f"[!] {warning} 条警告")

        return " | ".join(parts)

    def _build_plan_prompt(self) -> str:
        """构建今日规划 prompt"""
        okr = self._collect_okr()
        health = self._collect_health()
        info = self._collect_info()

        okr_text = ""
        for obj in okr.get("objectives", []):
            okr_text += f"\n- {obj['title']} (进度 {obj['progress']}%)"
            for kr in obj.get("krs", []):
                status = "✅" if kr["status"] == "completed" else f"{kr['progress']}%"
                okr_text += f"\n  - {kr['title']}: {status}"

        health_text = ""
        for metric, data in health.get("today", {}).items():
            health_text += f"\n- {data['label']}: {data['value']}{data['unit']}"

        return f"""你是 Aether 主脑。请根据以下数据，为用户生成今日规划建议。

## 当前 OKR
{okr_text if okr_text else "暂无目标"}

## 今日健康数据
{health_text if health_text else "暂无记录"}

## 未读信息
{info.get('unread_count', 0)} 篇未读文章

请给出简洁的今日规划建议（3-5 条），包括：
1. OKR 相关的优先任务
2. 健康方面的建议
3. 信息处理建议

用中文回复，简洁实用。"""

    async def generate_daily_plan(self) -> str:
        """用 LLM 生成今日规划"""
        if not self.llm:
            return "LLM 未配置，无法生成规划"

        try:
            from aether.core.llm.base import Message
            prompt = self._build_plan_prompt()
            messages = [Message(role="user", content=prompt)]
            result = ""
            async for chunk in self.llm.chat_stream(messages):
                result += chunk
            return result
        except Exception as e:
            logger.error(f"生成规划失败: {e}")
            return f"生成规划失败: {e}"
