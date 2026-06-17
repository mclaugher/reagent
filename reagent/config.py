import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).parent.parent

ATTOM_API_KEY = os.getenv("ATTOM_API_KEY", "")

SMTP_USER = os.getenv("SMTP_USER", "")
SMTP_APP_PASSWORD = os.getenv("SMTP_APP_PASSWORD", "")
ALERT_EMAIL = os.getenv("ALERT_EMAIL", SMTP_USER)

DEADLINE_ALERT_DAYS = int(os.getenv("DEADLINE_ALERT_DAYS", "7"))

DB_PATH = BASE_DIR / "reagent.db"
OFFERS_DIR = BASE_DIR / "offers"
OFFERS_DIR.mkdir(exist_ok=True)
