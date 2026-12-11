import logging
from dataclasses import dataclass
from typing import List, Optional
from urllib.parse import urlencode, urlparse, urlunparse, parse_qs

import requests

from config import (
    AFFILIO_SELECT_URL,
    AFFILIO_UTM_PARAMS,
    CHROME_CDP_URL,
    DIGIKALA_BEST_SELLING_API,
    REQUEST_TIMEOUT,
)

logger = logging.getLogger(__name__)


@dataclass
class Product:
    digikala_id: str
    title: str
    price_toman: int
    image_url: str
    affiliate_url: str
    specs: str = ""
    commission_info: str = ""


def _append_utm(url: str, utm_query: str) -> str:
    if not utm_query:
        return url
    parsed = urlparse(url)
    qs = parse_qs(parsed.query)
    for pair in utm_query.split("&"):
        if "=" in pair:
            k, v = pair.split("=", 1)
            qs[k] = [v]
    new_query = urlencode(qs, doseq=True)
    return urlunparse(parsed._replace(query=new_query))


def fetch_from_affilio_cdp(limit: int = 10) -> List[Product]:
    """
    Method 1 (Priority): Connect to logged-in Chrome on port 9222 and extract
    best-selling / high-commission products from Affilio.
    """
    products: List[Product] = []
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        logger.warning("Playwright is not installed; skipping CDP Affilio fetch.")
        return products

    try:
        with sync_playwright() as p:
            browser = p.chromium.connect_over_cdp(CHROME_CDP_URL, timeout=5000)
            context = browser.contexts[0] if browser.contexts else browser.new_context()
            page = context.new_page()
            page.goto(AFFILIO_SELECT_URL, wait_until="domcontentloaded", timeout=20000)
            page.wait_for_timeout(3000)

            cards = page.query_selector_all("[data-testid='product-card'], .product-card")
            for card in cards[:limit]:
                title_el = card.query_selector("h3, h4, .product-title")
                link_el = card.query_selector("a[href*='aflo.ir'], a[href*='digikala']")
                img_el = card.query_selector("img")
                if not title_el or not link_el:
                    continue
                title = title_el.inner_text().strip()
                href = link_el.get_attribute("href") or ""
                img_url = img_el.get_attribute("src") if img_el else ""
                dk_id = href.rstrip("/").split("/")[-1]
                products.append(
                    Product(
                        digikala_id=dk_id,
                        title=title,
                        price_toman=0,
                        image_url=img_url or "",
                        affiliate_url=href,
                        specs="انتخاب‌شده از پنل افیلیو",
                    )
                )
            page.close()
    except Exception as exc:
        logger.warning("Affilio CDP fetch failed (%s); will use Digikala API fallback.", exc)

    return products


def fetch_from_digikala_api(limit: int = 10) -> List[Product]:
    """
    Method 2 (Fast Fallback): Fetch best-selling products from Digikala API
    and append Affilio UTM parameters.
    """
    products: List[Product] = []
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
        "Accept": "application/json",
    }
    try:
        resp = requests.get(DIGIKALA_BEST_SELLING_API, headers=headers, timeout=REQUEST_TIMEOUT)
        resp.raise_for_status()
        payload = resp.json()
        items = payload.get("data", {}).get("products", [])
        for item in items[:limit]:
            dk_id = str(item.get("id", "")).strip()
            title = item.get("title_fa", "").strip()
            if not dk_id or not title:
                continue

            price_rial = (
                item.get("default_variant", {})
                .get("price", {})
                .get("selling_price", 0)
            )
            price_toman = int(price_rial) // 10 if price_rial else 0

            images = item.get("images", {}).get("main", {}).get("url", [])
            image_url = images[0] if isinstance(images, list) and images else ""

            raw_url = f"https://www.digikala.com/product/dkp-{dk_id}/"
            affiliate_url = _append_utm(raw_url, AFFILIO_UTM_PARAMS)

            rating = item.get("rating", {}).get("rate", "")
            specs = f"امتیاز کاربران دیجی‌کالا: {rating}" if rating else "محصول پرفروش دیجی‌کالا"

            products.append(
                Product(
                    digikala_id=dk_id,
                    title=title,
                    price_toman=price_toman,
                    image_url=image_url,
                    affiliate_url=affiliate_url,
                    specs=specs,
                )
            )
    except Exception as exc:
        logger.error("Digikala best-selling API fetch failed: %s", exc)

    return products


def _enrich_with_affilio_short_links(products: List[Product]) -> List[Product]:
    """
    If Chrome CDP (port 9222) is available and logged into Affilio,
    generate real aflo.ir short links via /affiliate-links/create-link
    so every product appears in Affilio's 'عملکرد لینک‌ها'.
    """
    if not products:
        return products
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return products

    try:
        with sync_playwright() as p:
            browser = p.chromium.connect_over_cdp(CHROME_CDP_URL, timeout=4000)
            context = browser.contexts[0] if browser.contexts else browser.new_context()
            context.grant_permissions(["clipboard-read", "clipboard-write"], origin="https://publisher.affilio.ir")
            page = context.new_page()
            create_url = "https://publisher.affilio.ir/affiliate-links/create-link"
            for prod in products:
                try:
                    page.goto(create_url, wait_until="domcontentloaded", timeout=15000)
                    page.wait_for_timeout(1500)
                    title_input = page.get_by_role("textbox").nth(0)
                    url_input = page.get_by_role("textbox").nth(1)
                    title_input.fill(prod.title[:80])
                    raw_url = f"https://www.digikala.com/product/dkp-{prod.digikala_id}/"
                    url_input.fill(raw_url)
                    page.wait_for_timeout(500)
                    copy_btn = page.locator('button:has-text("کپی لینک")')
                    copy_btn.click()
                    page.wait_for_timeout(1500)
                    clip_text = page.evaluate("navigator.clipboard.readText()")
                    if clip_text and "aflo.ir" in clip_text:
                        prod.affiliate_url = clip_text.strip()
                        logger.info("Generated real Affilio link for %s: %s", prod.digikala_id, prod.affiliate_url)
                except Exception as inner_exc:
                    logger.warning("Could not create aflo.ir link for %s: %s", prod.digikala_id, inner_exc)
            page.close()
    except Exception as exc:
        logger.warning("Affilio CDP short-link enrichment skipped (%s).", exc)
    return products


def get_best_products(limit: int = 10) -> List[Product]:
    """Fetch best-selling products and enrich with real aflo.ir links if CDP is available."""
    products = fetch_from_digikala_api(limit=limit)
    if products:
        return _enrich_with_affilio_short_links(products)
    return fetch_from_affilio_cdp(limit=limit)
