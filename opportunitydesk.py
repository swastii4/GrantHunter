"""
scraper/opportunitydesk.py — Live scraper for opportunitydesk.org
WordPress-based site — clean HTML, no JS required, very reliable.
Focuses on international scholarships, fellowships, and grants.
"""

import re
import requests
from bs4           import BeautifulSoup
from matcher.store import save_scholarship

BASE_URL   = "https://opportunitydesk.org"
SEARCH_URL = f"{BASE_URL}/category/scholarships/"
SCRAPE_MAX = 20

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                  "AppleWebKit/537.36 (KHTML, like Gecko) "
                  "Chrome/120.0.0.0 Safari/537.36",
    "Accept-Language": "en-US,en;q=0.9",
}


def _scrape_listing(page_num: int = 1) -> list:
    """Scrape listing page and return list of {title, url, excerpt}."""
    url = SEARCH_URL if page_num == 1 else f"{SEARCH_URL}page/{page_num}/"
    try:
        resp = requests.get(url, headers=HEADERS, timeout=15)
        resp.raise_for_status()
    except Exception as e:
        print(f"   ⚠  Listing page {page_num} failed: {e}")
        return []

    soup    = BeautifulSoup(resp.text, "html.parser")
    items   = []

    # opportunitydesk uses standard WordPress post structure
    posts = soup.find_all("article") or soup.find_all("div", class_=re.compile(r"post|entry|item", re.I))

    for post in posts:
        try:
            title_el = post.find(["h1","h2","h3"])
            if not title_el:
                continue
            title = title_el.get_text(strip=True)
            if len(title) < 10:
                continue

            link_el = title_el.find("a") or post.find("a", href=True)
            url_val  = link_el["href"] if link_el else ""

            excerpt_el = post.find("p") or post.find(class_=re.compile(r"excerpt|summary|desc", re.I))
            excerpt    = excerpt_el.get_text(strip=True)[:300] if excerpt_el else title

            items.append({"title": title, "url": url_val, "excerpt": excerpt})
        except Exception:
            continue

    return items


def _scrape_detail(item: dict) -> dict | None:
    """Scrape individual scholarship page for full details."""
    if not item.get("url"):
        return None

    try:
        resp = requests.get(item["url"], headers=HEADERS, timeout=15)
        resp.raise_for_status()
    except Exception as e:
        print(f"   ⚠  Detail failed for {item['title'][:40]}: {e}")
        return None

    soup      = BeautifulSoup(resp.text, "html.parser")
    full_text = soup.get_text(separator=" ", strip=True)

    # Get main content
    content_el = (soup.find("div", class_=re.compile(r"entry-content|post-content|article-content", re.I))
                  or soup.find("article"))
    content_text = content_el.get_text(separator=" ", strip=True)[:600] if content_el else item["excerpt"]

    # Extract amount / award value
    amount = "See scholarship page"
    for pattern in [r"(USD|GBP|EUR|₹|Rs\.?)\s*[\d,]+", r"[\$£€]\s*[\d,]+",
                    r"full(y)?\s+fund", r"fully\s+funded", r"stipend\s+of"]:
        m = re.search(pattern, full_text, re.I)
        if m:
            # get surrounding context
            start = max(0, m.start() - 10)
            amount = full_text[start:m.end() + 30].strip()[:80]
            break

    # Extract deadline
    deadline = "See scholarship page"
    for pattern in [
        r"deadline[:\s]+([A-Za-z]+\s+\d{1,2},?\s+\d{4})",
        r"apply\s+by[:\s]+([A-Za-z]+\s+\d{1,2},?\s+\d{4})",
        r"(January|February|March|April|May|June|July|August|September|"
        r"October|November|December)\s+\d{1,2},?\s+\d{4}",
    ]:
        m = re.search(pattern, full_text, re.I)
        if m:
            deadline = m.group(1) if m.lastindex else m.group(0)
            deadline = deadline.strip()[:60]
            break

    # Infer if open to Indians
    lower = full_text.lower()
    if "india" not in lower and "indian" not in lower and "developing countri" not in lower:
        if "international" not in lower and "worldwide" not in lower:
            return None  # Skip scholarships not relevant to Indian students

    # Infer min percentage
    pct_m   = re.search(r"(\d{2,3})\s*%|(\d\.\d)\s*(GPA|gpa)", full_text)
    min_pct = 0
    if pct_m:
        val = pct_m.group(1) or pct_m.group(2)
        try:
            num = float(val)
            min_pct = int(num) if num > 4 else int(num / 4.0 * 100)  # convert GPA
        except Exception:
            pass

    return {
        "title":          item["title"][:150],
        "description":    content_text,
        "eligibility":    content_text,
        "amount":         amount,
        "deadline":       deadline,
        "url":            item["url"],
        "source_type":    "international",
        "state":          "All India",
        "category":       "All",
        "min_percentage": min(min_pct, 95),
        "max_income":     9999999,
        "course":         "All",
    }


def scrape_opportunitydesk(limit: int = SCRAPE_MAX):
    """Scrape opportunitydesk.org for international scholarships."""
    print(f"🌍 Scraping opportunitydesk.org (live) …")
    saved = 0

    all_items = []
    for page_num in range(1, 4):
        items = _scrape_listing(page_num)
        all_items.extend(items)
        print(f"   Page {page_num}: {len(items)} listings found")
        if len(all_items) >= limit:
            break

    all_items = all_items[:limit]
    print(f"   → Fetching details for {len(all_items)} opportunities …")

    for i, item in enumerate(all_items):
        detail = _scrape_detail(item)
        if detail:
            detail["id"] = f"od_{i+1:04d}"
            save_scholarship(detail)
            saved += 1
        if (i + 1) % 5 == 0:
            print(f"   → {i+1}/{len(all_items)} processed …")

    print(f"✅ opportunitydesk.org: {saved} scholarships scraped and indexed.")
    return saved
