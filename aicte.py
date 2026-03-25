"""
scraper/aicte.py — Scraper for AICTE scholarship schemes.
aicte-india.org has mostly static HTML pages — more reliable than NSP.
"""

import asyncio
import re
from bs4           import BeautifulSoup
from matcher.store import save_scholarship

BASE_URL  = "https://www.aicte-india.org"
SCHEMES_URL = f"{BASE_URL}/schemes/students-development-schemes"
SCRAPE_MAX  = 15

KNOWN_AICTE_SCHEMES = [
    {
        "path": "/schemes/students-development-schemes/Pragati",
        "title": "AICTE Pragati Scholarship for Girl Students",
        "category": "All",
        "max_income": 800000,
        "min_percentage": 0,
        "course": "Technical B.Tech B.Arch B.Pharma",
    },
    {
        "path": "/schemes/students-development-schemes/Saksham",
        "title": "AICTE Saksham Scholarship for Differently Abled",
        "category": "PWD",
        "max_income": 800000,
        "min_percentage": 0,
        "course": "Technical",
    },
    {
        "path": "/schemes/students-development-schemes/swanath-scholarship-scheme",
        "title": "AICTE Swanath Scholarship Scheme",
        "category": "All",
        "max_income": 800000,
        "min_percentage": 0,
        "course": "Technical",
    },
]


async def _scrape_scheme_page(page, scheme: dict) -> dict | None:
    url = BASE_URL + scheme["path"]
    try:
        await page.goto(url, wait_until="domcontentloaded", timeout=20000)
        await page.wait_for_timeout(1500)
        content = await page.content()
        soup    = BeautifulSoup(content, "html.parser")

        # Extract description from main content
        main    = soup.find("main") or soup.find("div", class_=re.compile(r"content|main|body", re.I))
        desc    = main.get_text(separator=" ", strip=True)[:500] if main else scheme["title"]

        # Extract amount
        amount  = "As per AICTE scheme"
        amt_m   = re.search(r"(₹[\d,]+|Rs\.?\s*[\d,]+|\d+,\d{3})\s*(per\s+\w+)?", desc, re.I)
        if amt_m:
            amount = amt_m.group(0)[:80]

        # Extract deadline
        deadline = "As per AICTE portal"
        dl_m     = re.search(r"(last date|deadline|apply by)[:\s]+([A-Za-z0-9 ,]+\d{4})", desc, re.I)
        if dl_m:
            deadline = dl_m.group(2).strip()[:60]

        return {
            "title":          scheme["title"],
            "description":    desc,
            "eligibility":    desc,
            "amount":         amount,
            "deadline":       deadline,
            "url":            url,
            "source_type":    "central",
            "state":          "All India",
            "category":       scheme["category"],
            "min_percentage": scheme["min_percentage"],
            "max_income":     scheme["max_income"],
            "course":         scheme["course"],
        }
    except Exception as e:
        print(f"   ⚠  AICTE page failed ({scheme['title'][:40]}): {e}")
        return None


async def _run(limit: int):
    try:
        from playwright.async_api import async_playwright
    except ImportError:
        print("❌ Playwright not installed.")
        return 0

    print(f"🎓 Scraping aicte-india.org …")
    saved = 0

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                       "AppleWebKit/537.36 Chrome/120.0.0.0 Safari/537.36"
        )
        page = await context.new_page()

        # First try to discover additional scheme links from the schemes listing page
        extra_schemes = []
        try:
            await page.goto(SCHEMES_URL, wait_until="domcontentloaded", timeout=20000)
            await page.wait_for_timeout(1500)
            content = await page.content()
            soup    = BeautifulSoup(content, "html.parser")

            known_paths = {s["path"] for s in KNOWN_AICTE_SCHEMES}
            for a in soup.find_all("a", href=re.compile(r"/schemes/students", re.I)):
                href = a["href"]
                if href not in known_paths and "/students-development-schemes/" in href:
                    extra_schemes.append({
                        "path": href,
                        "title": a.get_text(strip=True) or "AICTE Scholarship Scheme",
                        "category": "All",
                        "max_income": 9999999,
                        "min_percentage": 0,
                        "course": "Technical",
                    })
        except Exception:
            pass

        all_schemes = (KNOWN_AICTE_SCHEMES + extra_schemes)[:limit]

        for i, scheme in enumerate(all_schemes):
            result = await _scrape_scheme_page(page, scheme)
            if result:
                result["id"] = f"aicte_{i+1:04d}"
                save_scholarship(result)
                saved += 1

        await browser.close()

    print(f"✅ AICTE: {saved} schemes scraped and indexed.")
    return saved


def scrape_aicte(limit: int = SCRAPE_MAX):
    return asyncio.run(_run(limit))
