"""Optional Amazon SES e-mail notification service."""

import logging
from typing import Any

from app.config import Settings

logger = logging.getLogger("app.email")


class EmailService:
    def __init__(self, ses_client: Any, settings: Settings) -> None:
        self._ses = ses_client
        self._settings = settings

    def send_moderation_notice(
        self,
        *,
        recipient_email: str,
        filename: str,
        status: str,
        reason: str,
        email_enabled_for_user: bool = True,
    ) -> bool:
        if not self._settings.ses_enabled or not email_enabled_for_user:
            return False

        subject = f"[Image Moderation] '{filename}' status: {status.upper()}"
        body_text = (
            f"Your image '{filename}' has been updated to status '{status}'.\n\n"
            f"Details: {reason}\n"
        )
        try:
            self._ses.send_email(
                Source=self._settings.ses_sender_email,
                Destination={"ToAddresses": [recipient_email]},
                Message={
                    "Subject": {"Data": subject, "Charset": "UTF-8"},
                    "Body": {"Text": {"Data": body_text, "Charset": "UTF-8"}},
                },
            )
            return True
        except Exception as exc:
            logger.warning(
                "SES send_email failed (non-fatal)",
                extra={"fields": {"recipient": recipient_email, "error": str(exc)}},
            )
            return False
