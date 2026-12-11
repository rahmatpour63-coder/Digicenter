import logging
from pathlib import Path
from typing import Dict, Any, Optional

import requests

from affilio_fetcher import Product
from config import (
    BALE_BOT_TOKEN,
    BALE_CHAT_ID,
    PIRANCENTER_API_URL,
    PIRANCENTER_CATEGORY,
    PIRANCENTER_NEIGHBORHOOD,
    PIRANCENTER_PHONE,
    REQUEST_TIMEOUT,
    TELEGRAM_BOT_TOKEN,
    TELEGRAM_CHAT_ID,
)

logger = logging.getLogger(__name__)


def build_pirancenter_payload(product: Product, description: str) -> Dict[str, Any]:
    """Build exact JSON payload required by Pirancenter API."""
    return {
        "type": "property",
        "title": product.title,
        "category": PIRANCENTER_CATEGORY,
        "neighborhood": PIRANCENTER_NEIGHBORHOOD,
        "price": product.price_toman,
        "urgent": False,
        "phone": PIRANCENTER_PHONE,
        "specs": product.specs,
        "description": description,
        "image": product.image_url,
    }


def publish_to_pirancenter(product: Product, description: str, dry_run: bool = False) -> bool:
    """POST listing to Pirancenter API."""
    payload = build_pirancenter_payload(product, description)
    if dry_run:
        logger.info("[DRY-RUN] Would POST to Pirancenter: %s", payload["title"])
        return True

    try:
        resp = requests.post(PIRANCENTER_API_URL, json=payload, timeout=REQUEST_TIMEOUT)
        resp.raise_for_status()
        logger.info("Published to Pirancenter: %s (status=%s)", product.title, resp.status_code)
        return True
    except Exception as exc:
        logger.error("Failed to publish to Pirancenter (%s): %s", product.digikala_id, exc)
        return False


def publish_to_telegram(video_path: Optional[Path], caption: str, dry_run: bool = False) -> bool:
    """Send MP4 promo video and caption to Telegram channel via Bot API."""
    if not TELEGRAM_BOT_TOKEN or not TELEGRAM_CHAT_ID:
        logger.info("Telegram credentials not configured; skipping Telegram upload.")
        return False

    if not video_path or not video_path.exists():
        logger.info("No MP4 video available; skipping Telegram upload.")
        return False

    if dry_run:
        logger.info("[DRY-RUN] Would send video %s to Telegram.", video_path.name)
        return True

    url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendVideo"
    try:
        with open(video_path, "rb") as vf:
            resp = requests.post(
                url,
                data={"chat_id": TELEGRAM_CHAT_ID, "caption": caption[:1024]},
                files={"video": vf},
                timeout=60,
            )
        resp.raise_for_status()
        logger.info("Published video to Telegram: %s", video_path.name)
        return True
    except Exception as exc:
        logger.error("Failed to publish video to Telegram: %s", exc)
        return False


def publish_to_bale(video_path: Optional[Path], caption: str, dry_run: bool = False) -> bool:
    """Send MP4 promo video and caption to Bale channel via Bot API."""
    if not BALE_BOT_TOKEN or not BALE_CHAT_ID:
        logger.info("Bale credentials not configured; skipping Bale upload.")
        return False

    if not video_path or not video_path.exists():
        logger.info("No MP4 video available; skipping Bale upload.")
        return False

    if dry_run:
        logger.info("[DRY-RUN] Would send video %s to Bale.", video_path.name)
        return True

    url = f"https://tapi.bale.ai/bot{BALE_BOT_TOKEN}/sendVideo"
    try:
        with open(video_path, "rb") as vf:
            resp = requests.post(
                url,
                data={"chat_id": BALE_CHAT_ID, "caption": caption[:1024]},
                files={"video": vf},
                timeout=60,
            )
        resp.raise_for_status()
        logger.info("Published video to Bale: %s", video_path.name)
        return True
    except Exception as exc:
        logger.error("Failed to publish video to Bale: %s", exc)
        return False
