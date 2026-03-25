"""
scraper/buddy4study.py — Live scraper for buddy4study.com
India's largest scholarship aggregator. Uses Playwright for JS rendering.

Install Playwright once:
    pip install playwright
    playwright install chromium
"""

import asyncio
import re
from bs4          import BeautifulSoup
from matcher.store import save_scholarship, count_scholarships

BASE_URL   = "https://www.buddy4study.com"
LIST_URL   = f"{BASE_URL}/scholarships"
SCRAPE_MAX = 30   # max scholarships to scrape per run


async def _scrape_listing_page(page, url: str) -> list:
    """Scrape a single listing page and return raw scholarship card data."""
    await page.goto(url, wait_until="networkidle", timeout=30000)
    await page.wait_for_timeout(2000)  # let JS settle

    content = await page.content()
    soup    = BeautifulSoup(content, "html.parser")

    scholarships = []

    # buddy4study uses cards with class patterns — find all scholarship links
    cards = soup.find_all("div", class_=re.compile(r"scholarship|card|listing", re.I))

    for card in cards:
        try:
            # Title
            title_el = card.find(["h2", "h3", "h4", "a"])
            if not title_el:
                continue
            title = title_el.get_text(strip=True)
            if len(title) < 10:
                continue

            # Link
            link_el = card.find("a", href=True)
            url_path = link_el["href"] if link_el else ""
            if url_path and not url_path.startswith("http"):
                url_path = BASE_URL + url_path

            # Amount
            amount = "N/A"
            amount_el = card.find(string=re.compile(r"₹|Rs\.|award|amount", re.I))
            if amount_el:
                amount = amount_el.strip()[:80]

            # Deadline
            deadline = "N/A"
            deadline_el = card.find(string=re.compile(r"deadline|last date|apply by", re.I))
            if deadline_el:
                parent_text = deadline_el.find_parent()
                if parent_text:
                    deadline = parent_text.get_text(strip=True)[:60]

            # Description
            desc_el = card.find("p")
            description = desc_el.get_text(strip=True)[:400] if desc_el else title

            scholarships.append({
                "title":       title,
                "description": description,
                "amount":      amount,
                "deadline":    deadline,
                "url":         url_path or LIST_URL,
            })
        except Exception:
            continue

    return scholarships


async def _scrape_detail_page(page, sch: dict) -> dict:
    """Visit individual scholarship page to extract full eligibility details."""
    if not sch.get("url") or sch["url"] == LIST_URL:
        return sch

    try:
        await page.goto(sch["url"], wait_until="domcontentloaded", timeout=20000)
        await page.wait_for_timeout(1500)
        content = await page.content()
        soup    = BeautifulSoup(content, "html.parser")

        # Extract eligibility section
        eligibility = ""
        for tag in soup.find_all(["h2", "h3", "h4", "strong"]):
            if re.search(r"eligib|criteria|who can", tag.get_text(), re.I):
                sibling = tag.find_next_sibling()
                if sibling:
                    eligibility = sibling.get_text(strip=True)[:500]
                break

        # Extract amount more precisely
        for tag in soup.find_all(string=re.compile(r"₹\s*[\d,]+", re.I)):
            sch["amount"] = tag.strip()[:80]
            break

        # Extract deadline more precisely
        for tag in soup.find_all(string=re.compile(r"\d{1,2}\s+\w+\s+\d{4}", re.I)):
            sch["deadline"] = tag.strip()[:60]
            break

        # Try to infer category from text
        full_text = soup.get_text().lower()
        category  = "All"
        if "sc/st" in full_text or "scheduled caste" in full_text:
            category = "SC ST"
        elif "obc" in full_text:
            category = "OBC"
        elif "girl" in full_text or "women" in full_text or "female" in full_text:
            category = "All"  # girls scholarship, open category
        elif "minority" in full_text:
            category = "Minority"

        # Infer state
        state = "All India"
        for s in ["Maharashtra", "Delhi", "Karnataka", "Tamil Nadu", "UP",
                  "Uttar Pradesh", "Gujarat", "Rajasthan", "West Bengal",
                  "Kerala", "Telangana", "Andhra Pradesh"]:
            if s.lower() in full_text:
                state = s
                break

        # Infer income limit
        income_match = re.search(r"income.*?(\d[\d,]+)\s*(lakh|lac|rupee|rs)", full_text, re.I)
        max_income   = 9999999
        if income_match:
            num = float(income_match.group(1).replace(",", ""))
            if "lakh" in income_match.group(2).lower() or "lac" in income_match.group(2).lower():
                num *= 100000
            max_income = int(num)

        # Infer min percentage
        pct_match   = re.search(r"(\d{2})\s*%|(\d{2})\s*percent", full_text, re.I)
        min_pct     = int(pct_match.group(1) or pct_match.group(2)) if pct_match else 0

        sch.update({
            "eligibility":    eligibility or sch.get("description", ""),
            "category":       category,
            "state":          state,
            "max_income":     max_income,
            "min_percentage": min_pct,
            "source_type":    "central",  # buddy4study aggregates all types
        })

    except Exception as e:
        print(f"   ⚠  Detail scrape failed for {sch.get('title','?')[:40]}: {e}")
        sch.setdefault("eligibility", sch.get("description", ""))
        sch.setdefault("category", "All")
        sch.setdefault("state", "All India")
        sch.setdefault("max_income", 9999999)
        sch.setdefault("min_percentage", 0)
        sch.setdefault("source_type", "central")

    return sch


async def _run(limit: int):
    try:
        from playwright.async_api import async_playwright
    except ImportError:
        print("❌ Playwright not installed. Run:\n   pip install playwright\n   playwright install chromium")
        return 0

    print(f"🌐 Scraping buddy4study.com (live) …")
    saved = 0

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                       "AppleWebKit/537.36 (KHTML, like Gecko) "
                       "Chrome/120.0.0.0 Safari/537.36"
        )
        page = await context.new_page()

        # Scrape listing pages (paginated)
        all_cards = []
        for page_num in range(1, 4):  # scrape up to 3 pages
            url = f"{LIST_URL}?page={page_num}" if page_num > 1 else LIST_URL
            try:
                cards = await _scrape_listing_page(page, url)
                all_cards.extend(cards)
                print(f"   Page {page_num}: {len(cards)} cards found")
                if len(all_cards) >= limit:
                    break
            except Exception as e:
                print(f"   ⚠  Page {page_num} failed: {e}")
                break

        all_cards = all_cards[:limit]
        print(f"   → Fetching details for {len(all_cards)} scholarships …")

        for i, sch in enumerate(all_cards):
            sch = await _scrape_detail_page(page, sch)
            sch["id"] = f"b4s_{i+1:04d}"
            save_scholarship(sch)
            saved += 1
            if (i + 1) % 5 == 0:
                print(f"   → {i+1}/{len(all_cards)} scraped …")

        await browser.close()

    print(f"✅ buddy4study: {saved} scholarships scraped and indexed.")
    return saved


def scrape_buddy4study(limit: int = SCRAPE_MAX):
    return asyncio.run(_run(limit))
