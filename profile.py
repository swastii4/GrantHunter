"""
matcher/profile.py — User profile management for GrantHunter.
Stores and loads the student profile as a JSON file.
"""

import json
import os
from pathlib import Path

PROFILE_PATH = "./data/profile.json"

CATEGORIES   = ["General", "OBC", "SC", "ST", "EWS", "PWD"]
INDIAN_STATES = [
    "Andhra Pradesh", "Arunachal Pradesh", "Assam", "Bihar", "Chhattisgarh",
    "Goa", "Gujarat", "Haryana", "Himachal Pradesh", "Jharkhand", "Karnataka",
    "Kerala", "Madhya Pradesh", "Maharashtra", "Manipur", "Meghalaya", "Mizoram",
    "Nagaland", "Odisha", "Punjab", "Rajasthan", "Sikkim", "Tamil Nadu",
    "Telangana", "Tripura", "Uttar Pradesh", "Uttarakhand", "West Bengal",
    "Delhi", "Jammu & Kashmir", "Ladakh", "Puducherry", "Chandigarh",
    "Andaman & Nicobar", "Dadra & Nagar Haveli", "Lakshadweep"
]


def _ensure_dir():
    Path("./data").mkdir(exist_ok=True)


def save_profile(profile: dict):
    _ensure_dir()
    with open(PROFILE_PATH, "w") as f:
        json.dump(profile, f, indent=2)


def load_profile() -> dict | None:
    if not os.path.exists(PROFILE_PATH):
        return None
    with open(PROFILE_PATH) as f:
        return json.load(f)


def profile_exists() -> bool:
    return os.path.exists(PROFILE_PATH)


def profile_to_query(profile: dict) -> str:
    """Convert profile to a natural language query for semantic search."""
    parts = []
    if profile.get("course"):
        parts.append(f"studying {profile['course']}")
    if profile.get("category"):
        parts.append(f"{profile['category']} category student")
    if profile.get("state"):
        parts.append(f"from {profile['state']}")
    if profile.get("income"):
        parts.append(f"family income below {profile['income']} rupees per year")
    if profile.get("percentage"):
        parts.append(f"scored {profile['percentage']} percent in last exam")
    return "Scholarship for student " + ", ".join(parts)


def profile_summary(profile: dict) -> str:
    return (
        f"  Name       : {profile.get('name', 'N/A')}\n"
        f"  Course     : {profile.get('course', 'N/A')}\n"
        f"  Category   : {profile.get('category', 'N/A')}\n"
        f"  State      : {profile.get('state', 'N/A')}\n"
        f"  Income     : ₹{profile.get('income', 'N/A')} / year\n"
        f"  Percentage : {profile.get('percentage', 'N/A')}%\n"
    )
