"""IMAP 邮件客户端"""

from __future__ import annotations

import email
import imaplib
from dataclasses import dataclass, field
from email.header import decode_header
from email.utils import parsedate_to_datetime
from datetime import datetime

from loguru import logger


@dataclass
class EmailMessage:
    """邮件摘要"""
    uid: int = 0
    sender: str = ""
    to: str = ""
    subject: str = ""
    body_preview: str = ""
    received_at: str = ""
    has_attachment: bool = False


class IMAPEmailClient:
    """IMAP 邮件客户端（只读，仅用于检查新邮件）"""

    def __init__(self, host: str, port: int, username: str, password: str, use_ssl: bool = True):
        self.host = host
        self.port = port
        self.username = username
        self.password = password
        self.use_ssl = use_ssl
        self._conn: imaplib.IMAP4_SSL | imaplib.IMAP4 | None = None

    def _connect(self):
        """建立 IMAP 连接"""
        if self._conn:
            return
        try:
            if self.use_ssl:
                self._conn = imaplib.IMAP4_SSL(self.host, self.port)
            else:
                self._conn = imaplib.IMAP4(self.host, self.port)
            self._conn.login(self.username, self.password)
            self._conn.select("INBOX", readonly=True)
            logger.debug(f"[邮件] 已连接 {self.host}:{self.port}")
        except Exception as e:
            self._conn = None
            raise ConnectionError(f"IMAP 连接失败: {e}") from e

    def _disconnect(self):
        """断开连接"""
        if self._conn:
            try:
                self._conn.logout()
            except Exception:
                pass
            self._conn = None

    def check_new(self, since_uid: int = 0) -> list[EmailMessage]:
        """检查新邮件（UID > since_uid）

        Args:
            since_uid: 上次检查的最大 UID，0 表示首次检查

        Returns:
            新邮件列表
        """
        self._connect()
        try:
            if since_uid > 0:
                # 搜索 UID 大于 since_uid 的邮件
                status, data = self._conn.uid("search", None, f"UID {since_uid + 1}:*")
            else:
                # 首次检查，只取最近 10 封
                status, data = self._conn.uid("search", None, "ALL")

            if status != "OK" or not data[0]:
                return []

            uids = data[0].split()
            if since_uid > 0:
                # 过滤掉 since_uid 本身（IMAP 范围是闭区间）
                uids = [u for u in uids if int(u) > since_uid]

            if not uids:
                return []

            # 限制最多 50 封，避免首次拉取过多
            uids = uids[-50:]

            return self._fetch_uids(uids)
        finally:
            self._disconnect()

    def fetch_recent(self, limit: int = 20) -> list[EmailMessage]:
        """获取最近 N 封邮件"""
        self._connect()
        try:
            status, data = self._conn.uid("search", None, "ALL")
            if status != "OK" or not data[0]:
                return []

            uids = data[0].split()[-limit:]
            return self._fetch_uids(uids)
        finally:
            self._disconnect()

    def _fetch_uids(self, uids: list[bytes]) -> list[EmailMessage]:
        """批量获取邮件摘要"""
        messages = []
        uid_str = b",".join(uids)

        status, fetch_data = self._conn.uid("fetch", uid_str, "(UID BODY.PEEK[HEADER.FIELDS (FROM TO SUBJECT DATE)])")
        if status != "OK":
            return messages

        # 同时获取正文预览
        status2, body_data = self._conn.uid("fetch", uid_str, "(UID BODY.PEEK[TEXT])")

        # 解析邮件头
        header_map: dict[int, bytes] = {}
        for item in fetch_data:
            if isinstance(item, tuple) and len(item) == 2:
                # item[0] 是类似 b'123 (UID 456 BODY[...] {...}'
                meta = item[0]
                uid = self._extract_uid(meta)
                if uid:
                    header_map[uid] = item[1]

        # 解析正文
        body_map: dict[int, str] = {}
        if status2 == "OK":
            for item in body_data:
                if isinstance(item, tuple) and len(item) == 2:
                    meta = item[0]
                    uid = self._extract_uid(meta)
                    if uid:
                        raw = item[1]
                        if isinstance(raw, bytes):
                            try:
                                body_map[uid] = raw.decode("utf-8", errors="replace")[:500]
                            except Exception:
                                body_map[uid] = raw.decode("latin-1", errors="replace")[:500]

        for uid, header_bytes in header_map.items():
            try:
                msg = email.message_from_bytes(header_bytes)
                mail = EmailMessage(
                    uid=uid,
                    sender=self._decode_header(msg.get("From", "")),
                    to=self._decode_header(msg.get("To", "")),
                    subject=self._decode_header(msg.get("Subject", "")),
                    body_preview=body_map.get(uid, "").strip()[:200],
                    received_at=self._parse_date(msg.get("Date", "")),
                    has_attachment=self._check_attachment(msg),
                )
                messages.append(mail)
            except Exception as e:
                logger.warning(f"[邮件] 解析邮件 UID={uid} 失败: {e}")

        messages.sort(key=lambda m: m.uid, reverse=True)
        return messages

    @staticmethod
    def _extract_uid(meta: bytes) -> int | None:
        """从 FETCH 响应头提取 UID"""
        try:
            parts = meta.decode().split()
            for i, p in enumerate(parts):
                if p == "UID" and i + 1 < len(parts):
                    return int(parts[i + 1])
        except Exception:
            pass
        return None

    @staticmethod
    def _decode_header(raw: str) -> str:
        """解码邮件头（MIME 编码）"""
        if not raw:
            return ""
        parts = decode_header(raw)
        result = []
        for data, charset in parts:
            if isinstance(data, bytes):
                result.append(data.decode(charset or "utf-8", errors="replace"))
            else:
                result.append(data)
        return "".join(result)

    @staticmethod
    def _parse_date(raw: str) -> str:
        """解析邮件日期"""
        if not raw:
            return ""
        try:
            dt = parsedate_to_datetime(raw)
            return dt.strftime("%Y-%m-%d %H:%M")
        except Exception:
            return raw[:20]

    @staticmethod
    def _check_attachment(msg: email.message.Message) -> bool:
        """检查是否有附件"""
        for part in msg.walk():
            disposition = part.get("Content-Disposition", "")
            if "attachment" in disposition:
                return True
        return False
