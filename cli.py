"""
cli.py — Terminal interface for GrantHunter.

Commands:
  setup       → index all scholarships into ChromaDB
  profile     → create or update your student profile
  match       → find scholarships matching your profile
  search      → free text search across all scholarships
  stats       → show database stats
  web         → start the web server
"""

import argparse
import sys

BOLD   = "\033[1m"
CYAN   = "\033[96m"
GREEN  = "\033[92m"
YELLOW = "\033[93m"
DIM    = "\033[2m"
RESET  = "\033[0m"

BANNER = f"""
{CYAN}{BOLD}
   ██████╗ ██████╗  █████╗ ███╗   ██╗████████╗
  ██╔════╝ ██╔══██╗██╔══██╗████╗  ██║╚══██╔══╝
  ██║  ███╗██████╔╝███████║██╔██╗ ██║   ██║
  ██║   ██║██╔══██╗██╔══██║██║╚██╗██║   ██║
  ╚██████╔╝██║  ██║██║  ██║██║ ╚████║   ██║
   ╚═════╝ ╚═╝  ╚═╝╚═╝  ╚═╝╚═╝  ╚═══╝   ╚═╝
  ██╗  ██╗██╗   ██╗███╗   ██╗████████╗███████╗██████╗
  ██║  ██║██║   ██║████╗  ██║╚══██╔══╝██╔════╝██╔══██╗
  ███████║██║   ██║██╔██╗ ██║   ██║   █████╗  ██████╔╝
  ██╔══██║██║   ██║██║╚██╗██║   ██║   ██╔══╝  ██╔══██╗
  ██║  ██║╚██████╔╝██║ ╚████║   ██║   ███████╗██║  ██║
  ╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═══╝   ╚═╝   ╚══════╝╚═╝  ╚═╝
{RESET}
{DIM}  Find scholarships you actually qualify for — powered by local AI{RESET}
"""


def cmd_setup():
    """Index all scholarships into ChromaDB."""
    from scraper.central       import scrape_central
    from scraper.state         import scrape_state
    from scraper.private       import scrape_private
    from scraper.international import scrape_international

    print(f"\n{CYAN}{BOLD}⚙  Setting up GrantHunter scholarship database …{RESET}\n")
    scrape_central()
    scrape_state()
    scrape_private()
    scrape_international()

    from matcher.store import count_scholarships
    total = count_scholarships()
    print(f"\n{GREEN}{BOLD}✅ Setup complete! {total} scholarships indexed.{RESET}")
    print(f"{DIM}   Run: python cli.py profile  → to set up your profile{RESET}\n")


def cmd_profile():
    """Interactive profile setup."""
    from matcher.profile import save_profile, load_profile, CATEGORIES, INDIAN_STATES

    print(f"\n{CYAN}{BOLD}👤 Student Profile Setup{RESET}\n")
    existing = load_profile() or {}

    def ask(prompt, default="", cast=str):
        val = input(f"  {prompt}{' [' + str(default) + ']' if default else ''}: ").strip()
        if not val and default:
            return cast(default)
        return cast(val) if val else default

    name       = ask("Full name", existing.get("name", ""))
    course     = ask("Course/Degree (e.g. B.Tech CS, BA Economics)", existing.get("course", ""))
    percentage = ask("Academic percentage (last exam)", existing.get("percentage", 0), float)

    print(f"\n  Categories: {', '.join(CATEGORIES)}")
    category = ask("Your category", existing.get("category", "General"))

    print(f"\n  States: (type your state name exactly)")
    state = ask("State of residence", existing.get("state", ""))

    income = ask("Annual family income in ₹ (e.g. 250000)", existing.get("income", 0), float)

    profile = {
        "name": name, "course": course, "percentage": percentage,
        "category": category, "state": state, "income": income
    }
    save_profile(profile)

    print(f"\n{GREEN}✅ Profile saved!{RESET}")
    print(f"   Run: {BOLD}python cli.py match{RESET}  → to find your scholarships\n")


def cmd_match(model="llama3"):
    """Find scholarships matching the user profile."""
    from matcher.profile import load_profile, profile_summary
    from matcher.match   import find_matches
    from matcher.store   import count_scholarships

    profile = load_profile()
    if not profile:
        print(f"{YELLOW}⚠  No profile found. Run: python cli.py profile{RESET}")
        return

    print(f"\n{CYAN}{BOLD}🔍 Finding scholarships for your profile …{RESET}")
    print(f"{DIM}{profile_summary(profile)}{RESET}")

    total   = count_scholarships()
    matches = find_matches(profile, model=model)

    if not matches:
        print(f"{YELLOW}😕 No matches found. Try updating your profile.{RESET}\n")
        return

    print(f"\n{GREEN}{BOLD}🎯 Found {len(matches)} matching scholarship(s) from {total} indexed:{RESET}\n")

    strength_colors = {"Strong": GREEN, "Moderate": CYAN, "Partial": YELLOW}

    for i, m in enumerate(matches, 1):
        color = strength_colors.get(m["match_strength"], CYAN)
        print(f"  {BOLD}{i}. {m['title']}{RESET}")
        print(f"     {color}● {m['match_strength']} Match{RESET}  |  {m['source_type'].upper()}")
        print(f"     💰 {m['amount']}")
        print(f"     📅 Deadline: {m['deadline']}  |  📍 {m['state']}")
        print(f"     💡 {m['reason']}")
        print(f"     🔗 {m['url']}")
        print()


def cmd_search(query: str):
    """Free text search."""
    from matcher.store import search_scholarships

    if not query:
        query = input("  Enter search query: ").strip()

    print(f"\n{CYAN}🔍 Searching for: \"{query}\" …{RESET}\n")
    results = search_scholarships(query, top_k=8)

    if not results:
        print(f"{YELLOW}No results found.{RESET}")
        return

    for i, (doc, score) in enumerate(results, 1):
        meta = doc.metadata
        print(f"  {BOLD}{i}. {meta.get('title', 'Unknown')}{RESET}")
        print(f"     {meta.get('source_type','').upper()}  |  💰 {meta.get('amount','N/A')}  |  📅 {meta.get('deadline','N/A')}")
        print(f"     🔗 {meta.get('url','')}")
        print()


def cmd_stats():
    """Show database stats."""
    from matcher.store   import count_scholarships
    from matcher.profile import load_profile, profile_summary, profile_exists

    total = count_scholarships()
    print(f"\n{CYAN}{BOLD}📊 GrantHunter Stats{RESET}")
    print(f"  Scholarships indexed: {BOLD}{total}{RESET}")
    if profile_exists():
        profile = load_profile()
        print(f"\n  Your profile:")
        print(f"{DIM}{profile_summary(profile)}{RESET}")
    else:
        print(f"  Profile: {YELLOW}Not set up yet. Run: python cli.py profile{RESET}")
    print()


def cmd_web():
    """Start the FastAPI web server."""
    import uvicorn
    print(f"\n{CYAN}{BOLD}🌐 Starting GrantHunter web server …{RESET}")
    print(f"{DIM}  Open: http://localhost:8000{RESET}\n")
    uvicorn.run("web.app:app", host="0.0.0.0", port=8000, reload=False)


if __name__ == "__main__":
    print(BANNER)

    parser = argparse.ArgumentParser(description="GrantHunter CLI")
    sub = parser.add_subparsers(dest="command")

    sub.add_parser("setup",   help="Index all scholarships into ChromaDB")
    sub.add_parser("profile", help="Set up your student profile")
    p_match = sub.add_parser("match", help="Find scholarships for your profile")
    p_match.add_argument("--model", default="llama3", help="Ollama model")
    p_search = sub.add_parser("search", help="Free text search")
    p_search.add_argument("query", nargs="?", default="", help="Search query")
    sub.add_parser("stats",   help="Show database stats")
    sub.add_parser("web",     help="Start the web server")

    args = parser.parse_args()

    if   args.command == "setup":   cmd_setup()
    elif args.command == "profile": cmd_profile()
    elif args.command == "match":   cmd_match(model=getattr(args, "model", "llama3"))
    elif args.command == "search":  cmd_search(getattr(args, "query", ""))
    elif args.command == "stats":   cmd_stats()
    elif args.command == "web":     cmd_web()
    else:
        print(f"  Commands: setup | profile | match | search | stats | web")
        print(f"  Example:  {BOLD}python cli.py setup{RESET}")
        print(f"            {BOLD}python cli.py profile{RESET}")
        print(f"            {BOLD}python cli.py match{RESET}")
        print(f"            {BOLD}python cli.py web{RESET}\n")
