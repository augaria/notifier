import json
import time
from dataclasses import dataclass
from logging import getLogger
from typing import Any

import requests

from ..core.base import BaseNotifier, NotifyResult
from ..core.config import BaseNotifierConfig
from ..core.message import Level, Notification

logger = getLogger(__name__)

_TOKEN_URL = (
    "https://api.weixin.qq.com/cgi-bin/token"
    "?grant_type=client_credential&appid={app_id}&secret={app_secret}"
)
_SEND_URL = (
    "https://api.weixin.qq.com/cgi-bin/message/template/send"
    "?access_token={token}"
)

_LEVEL_COLOR: dict[Level, str] = {
    Level.DEBUG: "#888888",
    Level.INFO: "#000000",
    Level.WARNING: "#FF8C00",
    Level.ERROR: "#FF0000",
    Level.CRITICAL: "#8B0000",
}


@dataclass
class WeChatConfig(BaseNotifierConfig):
    app_id: str = ""
    app_secret: str = ""
    user_id: str = ""
    template_id: str = ""
    token_cache_path: str = "/tmp/wechat_token.json"


class WeChatNotifier(BaseNotifier):
    channel_name = "wechat"

    def __init__(self, config: WeChatConfig) -> None:
        super().__init__(config)
        self.cfg = config

    def _get_access_token(self) -> str | None:
        cached = self._load_cached_token()
        if cached:
            return cached

        url = _TOKEN_URL.format(
            app_id=self.cfg.app_id, app_secret=self.cfg.app_secret
        )
        try:
            res = requests.get(url, timeout=10).json()
            token = res.get("access_token")
            if token:
                expires_at = time.time() + res.get("expires_in", 7200) - 300
                self._save_token(token, expires_at)
                return token
            logger.error("WeChat token response missing access_token: %s", res)
        except Exception as exc:
            logger.error("Failed to fetch WeChat access token: %s", exc)
        return None

    def _load_cached_token(self) -> str | None:
        try:
            with open(self.cfg.token_cache_path) as f:
                data = json.load(f)
                if time.time() < data["expires_at"]:
                    return data["access_token"]
        except (FileNotFoundError, KeyError, json.JSONDecodeError):
            pass
        return None

    def _save_token(self, token: str, expires_at: float) -> None:
        try:
            with open(self.cfg.token_cache_path, "w") as f:
                json.dump({"access_token": token, "expires_at": expires_at}, f)
        except OSError as exc:
            logger.warning("Could not cache WeChat token: %s", exc)

    def _send(self, notification: Notification) -> NotifyResult:
        token = self._get_access_token()
        if not token:
            return NotifyResult(
                success=False,
                channel=self.channel_name,
                error="Could not obtain WeChat access token",
            )

        template_data = self._build_template_data(notification)
        payload: dict[str, Any] = {
            "touser": self.cfg.user_id,
            "template_id": self.cfg.template_id,
            "data": template_data,
        }

        try:
            resp = requests.post(
                _SEND_URL.format(token=token),
                json=payload,
                timeout=10,
            ).json()
            if resp.get("errcode", 0) != 0:
                msg = f"WeChat API error {resp.get('errcode')}: {resp.get('errmsg')}"
                logger.error(msg)
                return NotifyResult(success=False, channel=self.channel_name, error=msg)
            logger.info("WeChat message sent: %s", notification.title)
            return NotifyResult(success=True, channel=self.channel_name)
        except Exception as exc:
            logger.error("Failed to send WeChat message: %s", exc)
            return NotifyResult(success=False, channel=self.channel_name, error=str(exc))

    def _build_template_data(self, notification: Notification) -> dict[str, Any]:
        """
        Use caller-supplied template data when present (via notification.extras),
        otherwise fall back to a generic title/content mapping.

        To supply custom template data::

            notification = Notification(
                level=Level.WARNING,
                title="High Traffic",
                body="...",
                extras={"wechat_data": {"usage": {"value": "123.45", "color": "#FF0000"}}},
            )
        """
        if "wechat_data" in notification.extras:
            return notification.extras["wechat_data"]

        color = _LEVEL_COLOR.get(notification.level, "#000000")
        return {
            "title": {"value": notification.title, "color": color},
            "content": {"value": notification.body, "color": "#000000"},
        }
