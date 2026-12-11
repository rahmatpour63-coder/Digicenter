import argparse
import logging
import sys

from affilio_fetcher import get_best_products
from config import LOG_DIR, MAX_PRODUCTS_PER_RUN
from content_generator import (
    build_promo_video,
    generate_poster_9_16,
    generate_seo_description,
    generate_tts_narration,
)
from db import init_db, is_published, mark_published
from publisher import publish_to_bale, publish_to_pirancenter, publish_to_telegram

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[
        logging.FileHandler(LOG_DIR / "autopilot.log", encoding="utf-8"),
        logging.StreamHandler(sys.stdout),
    ],
)
logger = logging.getLogger("main")


def run_pipeline(limit: int = MAX_PRODUCTS_PER_RUN, dry_run: bool = False) -> int:
    """Run the daily Affilio -> Pirancenter & Telegram pipeline."""
    init_db()
    products = get_best_products(limit=limit * 3)
    if not products:
        logger.warning("No products fetched. Exiting.")
        return 0

    published_count = 0
    for product in products:
        if published_count >= limit:
            break
        if is_published(product.digikala_id):
            logger.info("Skipping already published product: %s", product.digikala_id)
            continue

        description = generate_seo_description(product)
        poster = generate_poster_9_16(product)
        audio = generate_tts_narration(product)
        video = build_promo_video(poster, audio, product.digikala_id)

        ok = publish_to_pirancenter(product, description, dry_run=dry_run)
        if ok:
            publish_to_telegram(video, description, dry_run=dry_run)
            publish_to_bale(video, description, dry_run=dry_run)
            if not dry_run:
                mark_published(
                    product.digikala_id,
                    product.title,
                    product.affiliate_url,
                    product.price_toman,
                )
            published_count += 1

    logger.info("Pipeline finished. Total published: %d", published_count)
    return published_count


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Affilio -> Pirancenter Daily Autopilot")
    parser.add_argument("--limit", type=int, default=MAX_PRODUCTS_PER_RUN, help="Max products per run")
    parser.add_argument("--dry-run", action="store_true", help="Run without posting or writing to DB")
    args = parser.parse_args()
    run_pipeline(limit=args.limit, dry_run=args.dry_run)
