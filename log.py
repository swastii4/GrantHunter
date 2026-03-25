"""
notifier/log.py — Save new scholarship matches to a persistent JSON log file.
Every time a new match is found that wasn't seen before, it's logged here.
"""

import json
import os
from datetime import datetime
from pathlib import Path

LOG_PATH = "./data/notifications.json"


def _load_log() -> list:
    Path("./data").mkdir(exist_ok=True)
    if not os.path.exists(LOG_PATH):
        return []
    with open(LOG_PATH) as f:
        try:
            return json.load(f)
        except json.JSONDecodeError:
            return []


def _save_log(log: list):
    with open(LOG_PATH, "w") as f:
        json.dump(log, f, indent=2)


def _load_seen_ids() -> set:
    """Return set of scholarship IDs already logged."""
    return {entry["scholarship_id"] for entry in _load_log()}


def log_new_matches(matches: list) -> list:
    """
    Compare matches against previously logged ones.
    Save new ones to log. Return only the NEW matches.
    """
    seen_ids  = _load_seen_ids()
    log       = _load_log()
    new_ones  = []

    for match in matches:
        sid = match.get("id", "")
        if sid and sid not in seen_ids:
            entry = {
                "scholarship_id":  sid,
                "title":           match.get("title", ""),
                "amount":          match.get("amount", ""),
                "deadline":        match.get("deadline", ""),
                "url":             match.get("url", ""),
                "source_type":     match.get("source_type", ""),
                "match_strength":  match.get("match_strength", ""),
                "reason":          match.get("reason", ""),
                "notified_at":     datetime.now().isoformat(),
            }
            log.append(entry)
            new_ones.append(match)
            seen_ids.add(sid)

    if new_ones:
        _save_log(log)
        print(f"📋 Logged {len(new_ones)} new match(es) to {LOG_PATH}")

    return new_ones


def get_all_logs() -> list:
    """Return all logged notifications (for web UI display)."""
    return _load_log()


def clear_log():
    """Wipe the notification log (for testing)."""
    _save_log([])
    print("🗑  Notification log cleared.")
