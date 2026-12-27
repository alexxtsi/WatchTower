import re

import httpx


TOKEN_REDACTION_RE = re.compile(r"\d{6,12}:[A-Za-z0-9_-]{20,}")


def sanitize_error(value: str, secret: str | None = None) -> str:
    text = value.replace(secret, "[REDACTED]") if secret else value
    text = TOKEN_REDACTION_RE.sub("[REDACTED]", text)
    text = text.replace("\n", " ").replace("\r", " ")
    return text[:500]


def send_telegram(bot_token: str, chat_id: str, message: str, timeout: float = 5.0) -> None:
    url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
    try:
        with httpx.Client(timeout=timeout) as client:
            response = client.post(url, json={"chat_id": chat_id, "text": message})
            if not 200 <= response.status_code < 300:
                raise RuntimeError(f"Telegram HTTP {response.status_code}")
    except httpx.RequestError as exc:
        raise RuntimeError(sanitize_error(str(exc), bot_token)) from exc
