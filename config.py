import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
OUTPUT_DIR = BASE_DIR / "output"
LOG_DIR = BASE_DIR / "logs"

for _d in (DATA_DIR, OUTPUT_DIR, LOG_DIR):
    _d.mkdir(parents=True, exist_ok=True)

DB_PATH = DATA_DIR / "published_products.db"

# Chrome DevTools Protocol (CDP) for logged-in Affilio session
CHROME_CDP_URL = os.getenv("CHROME_CDP_URL", "http://127.0.0.1:9222")
AFFILIO_SELECT_URL = "https://publisher.affilio.ir/affiliate-links/select-products"

# Digikala API fallback
DIGIKALA_BEST_SELLING_API = "https://api.digikala.com/v1/best-selling/"
AFFILIO_UTM_PARAMS = os.getenv(
    "AFFILIO_UTM_PARAMS",
    "utm_source=55222&utm_medium=Affilio&utm_id=122141&affid=NjMyNDFhYjktN2Y5MS00N2I4LWJhZDYtMjVkMWMyNzA1ODg3",
)

# Pirancenter API
PIRANCENTER_API_URL = os.getenv(
    "PIRANCENTER_API_URL",
    "https://pirancenter.shahramsade87.workers.dev/api/listings",
)
PIRANCENTER_PHONE = os.getenv("PIRANCENTER_PHONE", "09357958217")
PIRANCENTER_CATEGORY = "محصولات پرفروش و افیلیو"
PIRANCENTER_NEIGHBORHOOD = "پیرانشهر"

# Gemini API & TTS
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
GEMINI_TEXT_MODEL = os.getenv("GEMINI_TEXT_MODEL", "gemini-2.5-flash")
GEMINI_TTS_MODEL = os.getenv("GEMINI_TTS_MODEL", "gemini-2.5-flash-preview-tts")
GEMINI_TTS_VOICE = os.getenv("GEMINI_TTS_VOICE", "Puck")

# Optional local proxy fallback for Windows
LOCAL_PROXY = os.getenv("HTTPS_PROXY") or os.getenv("HTTP_PROXY") or "http://127.0.0.1:10808"

# Telegram Bot API
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "")

# Bale Bot API
BALE_BOT_TOKEN = os.getenv("BALE_BOT_TOKEN", "")
BALE_CHAT_ID = os.getenv("BALE_CHAT_ID", "")

# Pipeline settings
MAX_PRODUCTS_PER_RUN = int(os.getenv("MAX_PRODUCTS_PER_RUN", "5"))
REQUEST_TIMEOUT = int(os.getenv("REQUEST_TIMEOUT", "20"))
