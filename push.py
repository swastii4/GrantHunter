"""
notifier/push.py — Browser push notifications via Web Push Protocol (VAPID).

How it works:
  1. User opens the web UI and clicks "Enable Notifications"
  2. Browser sends a push subscription object to POST /subscribe
  3. We store the subscription in data/subscriptions.json
  4. When new matches are found, we push notifications to all subscribers
  5. The browser's service worker receives it and shows the notification

Setup:
  Generate VAPID keys once:
    python -c "
    from py_vapid import Vapid
    v = Vapid()
    v.generate_keys()
    print('PUBLIC:', v.public_key)
    print('PRIVATE:', v.private_key)
    "
  Add to .env: VAPID_PUBLIC_KEY, VAPID_PRIVATE_KEY, VAPID_CLAIMS_EMAIL
"""

import os
import json
from pathlib import Path
from dotenv  import load_dotenv

load_dotenv()

VAPID_PUBLIC_KEY   = os.getenv("VAPID_PUBLIC_KEY", "")
VAPID_PRIVATE_KEY  = os.getenv("VAPID_PRIVATE_KEY", "")
VAPID_CLAIMS_EMAIL = os.getenv("VAPID_CLAIMS_EMAIL", "mailto:test@example.com")
SUBS_PATH          = "./data/subscriptions.json"


def _load_subscriptions() -> list:
    Path("./data").mkdir(exist_ok=True)
    if not os.path.exists(SUBS_PATH):
        return []
    with open(SUBS_PATH) as f:
        try:
            return json.load(f)
        except Exception:
            return []


def _save_subscriptions(subs: list):
    with open(SUBS_PATH, "w") as f:
        json.dump(subs, f, indent=2)


def save_subscription(subscription: dict):
    """Save a new browser push subscription."""
    subs = _load_subscriptions()
    # Avoid duplicates by endpoint
    endpoints = {s.get("endpoint") for s in subs}
    if subscription.get("endpoint") not in endpoints:
        subs.append(subscription)
        _save_subscriptions(subs)
        print(f"🔔 New push subscription saved.")


def send_push_notifications(new_matches: list) -> int:
    """
    Send browser push notifications for new matches.
    Returns number of successful pushes.
    """
    if not new_matches:
        return 0

    if not VAPID_PUBLIC_KEY or not VAPID_PRIVATE_KEY:
        print("⚠  Push notifications not configured. "
              "Add VAPID keys to .env")
        return 0

    try:
        from pywebpush import webpush, WebPushException
    except ImportError:
        print("⚠  pywebpush not installed. Run: pip install pywebpush")
        return 0

    subs = _load_subscriptions()
    if not subs:
        print("⚠  No push subscribers yet.")
        return 0

    payload = json.dumps({
        "title": f"🎓 {len(new_matches)} New Scholarship Match(es)!",
        "body":  f"{new_matches[0].get('title','')} — {new_matches[0].get('amount','')}",
        "url":   "http://localhost:8000/matches",
        "count": len(new_matches),
    })

    sent = 0
    dead_subs = []

    for sub in subs:
        try:
            webpush(
                subscription_info=sub,
                data=payload,
                vapid_private_key=VAPID_PRIVATE_KEY,
                vapid_claims={"sub": VAPID_CLAIMS_EMAIL},
            )
            sent += 1
        except Exception as e:
            err_str = str(e)
            # 410 Gone = subscription expired, remove it
            if "410" in err_str or "404" in err_str:
                dead_subs.append(sub)
            else:
                print(f"⚠  Push failed for a subscriber: {e}")

    # Clean up dead subscriptions
    if dead_subs:
        subs = [s for s in subs if s not in dead_subs]
        _save_subscriptions(subs)

    if sent:
        print(f"🔔 Browser push sent to {sent} subscriber(s)")
    return sent


def get_vapid_public_key() -> str:
    return VAPID_PUBLIC_KEY
