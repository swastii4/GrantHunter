"""
scraper/nsp.py — Scraper for scholarships.gov.in (National Scholarship Portal).

⚠️  Honest note: NSP uses heavy JavaScript rendering, session cookies, and
occasional CAPTCHA. This scraper uses Playwright to handle JS rendering and
attempts best-effort extraction. It will work on the publicly visible listing
pages but cannot access login-gated content.
"""

import asyncio
import re
from bs4           import BeautifulSoup
from matcher.store import save_scholarship

BASE_URL   = "https://scholarships.gov.in"
LIST_URL   = f"{BASE_URL}/fresh/newstdRegFrm"
SCRAPE_MAX = 20


async def _run(limit: int):
    try:
        from playwright.async_api import async_playwright
    except ImportError:
        print("❌ Playwright not installed. Run:\n   pip install playwright\n   playwright install chromium")
        return 0

    print(f"🏛  Scraping scholarships.gov.in (NSP) …")
    saved = 0

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                       "AppleWebKit/537.36 Chrome/120.0.0.0 Safari/537.36"
        )
        page = await context.new_page()

        try:
            # NSP public scholarship listing
            await page.goto(BASE_URL, wait_until="networkidle", timeout=30000)
            await page.wait_for_timeout(3000)

            content = await page.content()
            soup    = BeautifulSoup(content, "html.parser")

            # Find scholarship items — NSP renders scheme names in tables/lists
            items = []

            # Try multiple selectors NSP has used historically
            for selector in ["table tr", ".scheme-list li", ".scholarship-item",
                              "div.row div.col", "ul.list-group li"]:
                found = soup.select(selector)
                if len(found) > 3:
                    items = found
                    break

            if not items:
                # Fallback: grab all text blocks that look like scheme names
                items = soup.find_all(string=re.compile(
                    r"scholarship|fellowship|stipend|award|scheme", re.I
                ))

            count = 0
            for item in items[:limit]:
                try:
                    if hasattr(item, "get_text"):
                        text = item.get_text(separator=" ", strip=True)
                    else:
                        text = str(item).strip()

                    if len(text) < 15 or len(text) > 600:
                        continue

                    # Skip navigation/boilerplate
                    if any(skip in text.lower() for skip in
                           ["login", "register", "home", "contact", "about",
                            "privacy", "menu", "click here"]):
                        continue

                    # Try to extract link
                    link_el = item.find("a", href=True) if hasattr(item, "find") else None
                    url = BASE_URL
                    if link_el:
                        href = link_el.get("href", "")
                        url  = href if href.startswith("http") else BASE_URL + href

                    # Infer metadata from text
                    full_text  = text.lower()
                    category   = "All"
                    if "sc " in full_text or "scheduled caste" in full_text:
                        category = "SC"
                    elif "st " in full_text or "scheduled tribe" in full_text:
                        category = "ST"
                    elif "obc" in full_text:
                        category = "OBC"
                    elif "minority" in full_text:
                        category = "Minority"
                    elif "ews" in full_text:
                        category = "EWS"

                    income_match = re.search(r"(\d[\d,.]+)\s*(lakh|lac)", full_text)
                    max_income   = 9999999
                    if income_match:
                        num = float(income_match.group(1).replace(",", ""))
                        max_income = int(num * 100000)

                    pct_match = re.search(r"(\d{2,3})\s*%", text)
                    min_pct   = int(pct_match.group(1)) if pct_match else 0

                    sch = {
                        "id":             f"nsp_{count+1:04d}",
                        "title":          text[:120],
                        "description":    text[:400],
                        "eligibility":    text[:400],
                        "amount":         "As per scheme",
                        "deadline":       "As per NSP portal",
                        "url":            url,
                        "source_type":    "central",
                        "state":          "All India",
                        "category":       category,
                        "min_percentage": min(min_pct, 95),
                        "max_income":     max_income,
                        "course":         "All",
                    }
                    save_scholarship(sch)
                    count += 1
                    saved += 1

                except Exception:
                    continue

            print(f"✅ NSP: {count} entries scraped from scholarships.gov.in")
            if count == 0:
                print("   ℹ️  NSP may have blocked the request or changed structure.")
                print(f"   → Fallback: Visit {BASE_URL} manually for latest schemes.")

        except Exception as e:
            print(f"⚠  NSP scraping failed: {e}")
            print(f"   → scholarships.gov.in is often unreliable for automated scraping.")

        finally:
            await browser.close()

    return saved


def scrape_nsp(limit: int = SCRAPE_MAX):
    return asyncio.run(_run(limit))
