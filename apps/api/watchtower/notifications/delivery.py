from watchtower.config import get_telegram_config
from watchtower.notifications.telegram import sanitize_error, send_telegram
from watchtower.repositories.notifications import SqlNotificationRepository


MAX_ATTEMPTS = 3


def deliver_pending(engine) -> int:
    config = get_telegram_config()
    if not config.configured:
        return 0

    repository = SqlNotificationRepository(engine)
    delivered = 0
    for row in repository.due_attempts(max_attempts=MAX_ATTEMPTS):
        try:
            send_telegram(
                config.bot_token,
                config.chat_id,
                row["message"],
            )
            repository.record_attempt(row["id"], success=True)
            delivered += 1
        except Exception as exc:
            repository.record_attempt(
                row["id"],
                success=False,
                error=sanitize_error(str(exc), config.bot_token),
            )
    return delivered
