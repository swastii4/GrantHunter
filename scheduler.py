"""
scheduler.py — GrantHunter background scheduler.

Runs every 24 hours:
  1. Scrapes all 4 sources for fresh scholarships
  2. Runs AI matching against the stored student profile
  3. Compares against previously seen matches
  4. Sends email + browser push notifications for NEW matches only
  5. Logs everything to data/notifications.json

Usage:
  python scheduler.py              ← runs scheduler + immediate first job
  python scheduler.py --now        ← run one job immediately and exit
"""

import argparse
import time
import sys
from datetime import datetime

from dotenv import load_dotenv
load_dotenv()

BOLD  = "\033[1m"
CYAN  = "\033[96m"
GREEN = "\033[92m"
DIM   = "\033[2m"
RESET = "\033[0m"


def run_scrape_job():
    """Full scrape → match → notify pipeline."""
    print(f"\n{CYAN}{BOLD}{'='*60}{RESET}")
    print(f"{CYAN}{BOLD}  GrantHunter Scheduled Job — {datetime.now().strftime('%d %b %Y %I:%M %p')}{RESET}")
    print(f"{CYAN}{BOLD}{'='*60}{RESET}\n")

    # ── Step 1: Scrape all sources ────────────────────────────────────────────
    print(f"{BOLD}Step 1/4 — Scraping live scholarship sources …{RESET}\n")

    total_scraped = 0

    # opportunitydesk.org — most reliable, no Playwright needed
    try:
        from scraper.opportunitydesk import scrape_opportunitydesk
        total_scraped += scrape_opportunitydesk(limit=20)
    except Exception as e:
        print(f"⚠  opportunitydesk scraper error: {e}")

    # buddy4study.com — Playwright needed
    try:
        from scraper.buddy4study import scrape_buddy4study
        total_scraped += scrape_buddy4study(limit=20)
    except Exception as e:
        print(f"⚠  buddy4study scraper error: {e}")

    # AICTE — Playwright needed
    try:
        from scraper.aicte import scrape_aicte
        total_scraped += scrape_aicte(limit=10)
    except Exception as e:
        print(f"⚠  AICTE scraper error: {e}")

    # NSP — best effort
    try:
        from scraper.nsp import scrape_nsp
        total_scraped += scrape_nsp(limit=10)
    except Exception as e:
        print(f"⚠  NSP scraper error: {e}")

    print(f"\n{GREEN}✅ Step 1 done — {total_scraped} scholarships scraped this run.{RESET}\n")

    # ── Step 2: Load student profile ──────────────────────────────────────────
    print(f"{BOLD}Step 2/4 — Loading student profile …{RESET}")
    from matcher.profile import load_profile, profile_summary, profile_exists

    if not profile_exists():
        print("⚠  No student profile found. Skipping match + notify steps.")
        print(f"   Run: {BOLD}python cli.py profile{RESET} to set up your profile.\n")
        return

    profile = load_profile()
    print(f"{DIM}{profile_summary(profile)}{RESET}")

    # ── Step 3: Run AI matching ───────────────────────────────────────────────
    print(f"{BOLD}Step 3/4 — Running AI matching …{RESET}")
    from matcher.match import find_matches
    matches = find_matches(profile)
    print(f"   → {len(matches)} total matches found\n")

    # ── Step 4: Filter new matches + notify ───────────────────────────────────
    print(f"{BOLD}Step 4/4 — Checking for new matches & sending notifications …{RESET}")
    from notifier.log          import log_new_matches
    from notifier.email_alert  import send_email_alert
    from notifier.push         import send_push_notifications

    new_matches = log_new_matches(matches)

    if not new_matches:
        print(f"   ℹ️  No new matches since last run. Nothing to notify.\n")
    else:
        print(f"\n  🎯 {len(new_matches)} NEW match(es) found!\n")
        for m in new_matches:
            print(f"   • {m['title'][:60]} ({m['match_strength']})")
        print()

        student_name = profile.get("name", "Student")

        # Email
        send_email_alert(new_matches, student_name=student_name)

        # Browser push
        send_push_notifications(new_matches)

    print(f"\n{GREEN}{BOLD}✅ Job complete at {datetime.now().strftime('%I:%M %p')}{RESET}\n")


def start_scheduler():
    """Start APScheduler to run every 24 hours."""
    try:
        from apscheduler.schedulers.blocking import BlockingScheduler
        from apscheduler.triggers.interval   import IntervalTrigger
    except ImportError:
        print("❌ APScheduler not installed. Run: pip install apscheduler")
        sys.exit(1)

    scheduler = BlockingScheduler()
    scheduler.add_job(
        run_scrape_job,
        trigger=IntervalTrigger(hours=24),
        id="scrape_and_notify",
        name="GrantHunter 24hr scrape job",
        replace_existing=True,
    )

    print(f"{CYAN}{BOLD}")
    print("  ██████╗ ██████╗  █████╗ ███╗   ██╗████████╗")
    print("  ██╔════╝ ██╔══██╗██╔══██╗████╗  ██║╚══██╔══╝")
    print("  ██║  ███╗██████╔╝███████║██╔██╗ ██║   ██║   ")
    print("  ██║   ██║██╔══██╗██╔══██║██║╚██╗██║   ██║   ")
    print("  ╚██████╔╝██║  ██║██║  ██║██║ ╚████║   ██║   ")
    print(f"  ╚═════╝ ╚═╝  ╚═╝╚═╝  ╚═╝╚═╝  ╚═══╝   ╚═╝{RESET}")
    print(f"\n{GREEN}  ✅ Scheduler started — runs every 24 hours{RESET}")
    print(f"{DIM}  First run: in 24 hours (use --now to run immediately){RESET}")
    print(f"{DIM}  Press Ctrl+C to stop{RESET}\n")

    try:
        # Run once immediately on startup
        print(f"{CYAN}  ▶ Running initial job now …{RESET}")
        run_scrape_job()
        scheduler.start()
    except (KeyboardInterrupt, SystemExit):
        print(f"\n{DIM}  Scheduler stopped.{RESET}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="GrantHunter background scheduler")
    parser.add_argument("--now", action="store_true",
                        help="Run one job immediately and exit (no scheduling)")
    args = parser.parse_args()

    if args.now:
        run_scrape_job()
    else:
        start_scheduler()
