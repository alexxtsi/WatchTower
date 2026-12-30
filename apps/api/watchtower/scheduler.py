import argparse
import logging
import math
import signal
from threading import Event

from sqlalchemy.exc import SQLAlchemyError

from watchtower.repositories.schedule import SqlScheduleRepository
from watchtower.repositories.approved_targets import ApprovedTargetRepository
from watchtower.security.targets import TargetAuthorizationService
from watchtower.services.monitor_service import TargetNotAllowedError, check_target


log = logging.getLogger(__name__)


def run_one(repository: SqlScheduleRepository) -> bool:
    claim = repository.claim()
    if claim is None:
        return False
    try:
        policy = TargetAuthorizationService(ApprovedTargetRepository(repository.engine))
        result = check_target(claim.monitor, claim.execution_id, policy)
        result.scheduled_at = claim.scheduled_at
    except TargetNotAllowedError:
        result = None
        log.warning("Blocked scheduled target for monitor %s", claim.monitor.id)
    except Exception:
        log.exception("Checker failed for scheduled execution %s", claim.execution_id)
        result = None
    repository.finish(claim, result)
    return True


def main() -> None:
    parser = argparse.ArgumentParser(description="Run due WatchTower checks")
    parser.add_argument("--poll-seconds", type=float, default=1.0)
    args = parser.parse_args()
    if not math.isfinite(args.poll_seconds) or not 0.01 <= args.poll_seconds <= 3600:
        parser.error("--poll-seconds must be between 0.01 and 3600")

    from watchtower.database import engine

    stopped = Event()
    for sig in (signal.SIGTERM, signal.SIGINT):
        signal.signal(sig, lambda *_: stopped.set())
    repository = SqlScheduleRepository(engine)
    try:
        while not stopped.is_set():
            try:
                if run_one(repository):
                    continue
            except SQLAlchemyError:
                log.error("Scheduler storage unavailable; retrying after poll interval")
            stopped.wait(args.poll_seconds)
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
