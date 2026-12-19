"""Module entrypoint: `.venv/bin/python -m app.worker`."""

from __future__ import annotations

from app.worker.runner import BackgroundWorker


def main() -> None:
    BackgroundWorker().serve_forever()


if __name__ == "__main__":
    main()
