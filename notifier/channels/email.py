import smtplib
from dataclasses import dataclass, field
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from logging import getLogger

from ..core.base import BaseNotifier, NotifyResult
from ..core.config import BaseNotifierConfig
from ..core.message import Notification

logger = getLogger(__name__)


@dataclass
class EmailConfig(BaseNotifierConfig):
    smtp_server: str = ""
    email: str = ""
    passkey: str = ""
    # If empty, the notification is sent to the sender address (self-notification).
    recipients: list[str] = field(default_factory=list)


class EmailNotifier(BaseNotifier):
    channel_name = "email"

    def __init__(self, config: EmailConfig) -> None:
        super().__init__(config)
        self.cfg = config

    def _send(self, notification: Notification) -> NotifyResult:
        recipients = self.cfg.recipients or [self.cfg.email]

        msg = MIMEMultipart()
        msg["From"] = self.cfg.email
        msg["To"] = ", ".join(recipients)
        msg["Subject"] = notification.title
        msg.attach(MIMEText(notification.body, "plain"))

        try:
            server = smtplib.SMTP(self.cfg.smtp_server, 25)
            server.starttls()
            server.login(self.cfg.email, self.cfg.passkey)
            server.sendmail(self.cfg.email, recipients, msg.as_string())
            server.quit()
            logger.info("Email sent: %s", notification.title)
            return NotifyResult(success=True, channel=self.channel_name)
        except Exception as exc:
            logger.error("Failed to send email: %s", exc)
            return NotifyResult(success=False, channel=self.channel_name, error=str(exc))
