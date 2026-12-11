import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from affilio_fetcher import Product, fetch_from_digikala_api
from content_generator import generate_seo_description
from db import init_db, is_published, mark_published
from publisher import build_pirancenter_payload, publish_to_pirancenter


class TestAutopilotPipeline(unittest.TestCase):
    def test_sqlite_deduplication(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = Path(tmpdir) / "test.db"
            init_db(db_path)
            self.assertFalse(is_published("12345", db_path))
            mark_published("12345", "Test Laptop", "https://aflo.ir/test", 15000000, db_path)
            self.assertTrue(is_published("12345", db_path))

    @patch("affilio_fetcher.requests.get")
    def test_digikala_api_fallback_parsing(self, mock_get):
        mock_resp = MagicMock()
        mock_resp.json.return_value = {
            "data": {
                "products": [
                    {
                        "id": 999111,
                        "title_fa": "گوشی موبایل تست",
                        "default_variant": {"price": {"selling_price": 100000000}},
                        "images": {"main": {"url": ["https://example.com/img.jpg"]}},
                        "rating": {"rate": 4.5},
                    }
                ]
            }
        }
        mock_resp.raise_for_status.return_value = None
        mock_get.return_value = mock_resp

        products = fetch_from_digikala_api(limit=1)
        self.assertEqual(len(products), 1)
        self.assertEqual(products[0].digikala_id, "999111")
        self.assertEqual(products[0].price_toman, 10000000)
        self.assertIn("utm_medium=Affilio", products[0].affiliate_url)
        self.assertIn("affid=", products[0].affiliate_url)

    def test_pirancenter_payload_structure(self):
        product = Product(
            digikala_id="555",
            title="لپ‌تاپ تست",
            price_toman=25000000,
            image_url="https://example.com/laptop.jpg",
            affiliate_url="https://aflo.ir/abc",
            specs="16GB RAM",
        )
        desc = generate_seo_description(product)
        payload = build_pirancenter_payload(product, desc)
        self.assertEqual(payload["type"], "property")
        self.assertEqual(payload["category"], "محصولات پرفروش و افیلیو")
        self.assertEqual(payload["neighborhood"], "پیرانشهر")
        self.assertEqual(payload["phone"], "09357958217")
        self.assertEqual(payload["price"], 25000000)
        self.assertIn("https://aflo.ir/abc", payload["description"])

    @patch("publisher.requests.post")
    def test_publish_to_pirancenter_success(self, mock_post):
        mock_resp = MagicMock()
        mock_resp.status_code = 201
        mock_resp.raise_for_status.return_value = None
        mock_post.return_value = mock_resp

        product = Product("1", "Test", 1000, "https://img", "https://aflo.ir/1")
        self.assertTrue(publish_to_pirancenter(product, "desc", dry_run=False))
        mock_post.assert_called_once()


if __name__ == "__main__":
    unittest.main()
