"""飞书 Webhook 机器人推送"""

from __future__ import annotations

import httpx
from loguru import logger


class FeishuNotifier:
    """飞书自定义机器人 Webhook 推送"""

    def __init__(self, webhook_url: str):
        self.webhook_url = webhook_url

    async def send_text(self, content: str) -> bool:
        """发送纯文本消息"""
        payload = {
            "msg_type": "text",
            "content": {"text": content},
        }
        return await self._post(payload)

    async def send_card(self, title: str, elements: list[dict], color: str = "blue") -> bool:
        """发送卡片消息（富文本）

        color: blue / green / red / orange / grey
        elements: 飞书卡片 elements 数组，如 [{"tag": "div", "text": {"content": "xxx"}}]
        """
        payload = {
            "msg_type": "interactive",
            "card": {
                "header": {
                    "title": {"tag": "plain_text", "content": title},
                    "template": color,
                },
                "elements": elements,
            },
        }
        return await self._post(payload)

    async def send_markdown(self, title: str, content: str, color: str = "blue") -> bool:
        """发送 Markdown 卡片"""
        elements = [
            {"tag": "div", "text": {"tag": "lark_md", "content": content}},
        ]
        return await self.send_card(title, elements, color)

    async def _post(self, payload: dict) -> bool:
        """发送请求到飞书 Webhook"""
        try:
            async with httpx.AsyncClient(timeout=10) as client:
                resp = await client.post(self.webhook_url, json=payload)
                data = resp.json()
                if data.get("code") == 0 or data.get("StatusCode") == 0:
                    logger.info("[飞书] 消息发送成功")
                    return True
                logger.error(f"[飞书] 发送失败: {data}")
                return False
        except Exception as e:
            logger.error(f"[飞书] 发送异常: {e}")
            return False
