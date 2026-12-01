from datetime import datetime, timezone


def utcnow():
    """Naive UTC for SQLite storage; API timestamps carry an explicit Z suffix."""
    return datetime.now(timezone.utc).replace(tzinfo=None)
