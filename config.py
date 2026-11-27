import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent

# Read .env manually to avoid external dependency issues if any
ENV_FILE = BASE_DIR / ".env"
if ENV_FILE.exists():
    with open(ENV_FILE, "r") as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip())

BOT_TOKEN = os.getenv("BOT_TOKEN", "9281455195:AAG-XOQugInoroWooazNTN_mG00-V343xU4")
ADMIN_IDS = [
    int(x.strip())
    for x in os.getenv("ADMIN_IDS", "7250129503").split(",")
    if x.strip().isdigit()
]
GATEWAY_URL = os.getenv(
    "GATEWAY_URL", "https://payment-wine-kappa.vercel.app/api/verify"
)
DEFAULT_UPI_ID = os.getenv("DEFAULT_UPI_ID", "akash-sumal@fam")
DEFAULT_PAYEE_NAME = os.getenv("DEFAULT_PAYEE_NAME", "Maxx Store")
DB_PATH = os.getenv("DB_PATH", str(BASE_DIR / "store.db"))
