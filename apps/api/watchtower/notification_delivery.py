import argparse
import signal
from threading import Event

from watchtower.notifications.delivery import deliver_pending


def main() -> None:
    parser = argparse.ArgumentParser(description="Deliver WatchTower notifications")
    parser.add_argument("--poll-seconds", type=float, default=5.0)
    args = parser.parse_args()

    from watchtower.database import engine

    stopped = Event()
    for sig in (signal.SIGTERM, signal.SIGINT):
        signal.signal(sig, lambda *_: stopped.set())

    try:
        while not stopped.is_set():
            deliver_pending(engine)
            stopped.wait(args.poll_seconds)
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
