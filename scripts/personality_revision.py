"""Content revisions for public personality feeds; publication dates are not content."""

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def latest_episode_pub_date(feed: dict[str, Any]) -> str | None:
    """Use original episode publication dates, never discovery/update dates."""
    latest = None
    latest_time = float("-inf")
    for episode in feed.get("episodes", []):
        value = episode.get("pub_date")
        if not isinstance(value, str):
            continue
        try:
            date = datetime.fromisoformat(value.replace("Z", "+00:00"))
            moment = date.replace(tzinfo=date.tzinfo or timezone.utc).timestamp()
        except (ValueError, OverflowError):
            continue
        if moment > latest_time:
            latest, latest_time = value, moment
    return latest


def stamp_feed_revision(feed: dict[str, Any], index: dict[str, Any] | None = None) -> str:
    content = {key: value for key, value in feed.items() if key not in {"updatedAt", "revision"}}
    revision = hashlib.sha256(json.dumps(
        content, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False,
    ).encode("utf-8")).hexdigest()
    feed["revision"] = revision
    if index is not None:
        for person in index.get("personalities", []):
            if person.get("id") == feed.get("id"):
                person["revision"] = revision
                person["latest_episode_pub_date"] = latest_episode_pub_date(feed)
    return revision


def main() -> None:
    """Refresh revisions after hand-editing public JSON, without rediscovery."""
    root = Path(__file__).resolve().parents[1]
    index_path = root / "data/v1/personalities.json"
    index = json.loads(index_path.read_text(encoding="utf-8"))
    for path in sorted((root / "data/v1/personalities").glob("*.json")):
        feed = json.loads(path.read_text(encoding="utf-8"))
        if feed.get("id") != path.stem or not isinstance(feed.get("episodes"), list):
            raise ValueError(f"Invalid personality feed: {path.name}")
        stamp_feed_revision(feed, index)
        text = json.dumps(feed, indent=2, ensure_ascii=False) + "\n"
        if path.read_text(encoding="utf-8") != text:
            path.write_text(text, encoding="utf-8")
    text = json.dumps(index, indent=2, ensure_ascii=False) + "\n"
    if index_path.read_text(encoding="utf-8") != text:
        index_path.write_text(text, encoding="utf-8")


if __name__ == "__main__":
    main()
