import os
from pathlib import Path

REPO = Path(__file__).parent.parent.parent
SKILLS = REPO / "skills"
TRADER_DIR = Path(os.environ.get("TRADER_DIR", str(REPO / "trader")))
CACHE_DB = Path(os.environ.get("CACHE_DB", str(REPO / "app" / "data" / "cache.db")))

VERSION = "0.1.0"

# Live polling (seconds)
LIVE_TAKT = int(os.environ.get("LIVE_TAKT", "10"))

# Cache TTLs (seconds)
TTL_5M = 60
TTL_1D = 24 * 3600          # refreshed once per calendar day at read time
TTL_FX = 10 * 60
TTL_SUCHE = 7 * 24 * 3600
TTL_TURBO = 24 * 3600
TTL_IDEEN = 15 * 60

# Throttle – min gap between requests per host (seconds)
ABSTAND = {
    "query2.finance.yahoo.com": 0.5,
    "query1.finance.yahoo.com": 0.5,
    "feeds.finance.yahoo.com": 0.5,
    "www.ls-tc.de": 1.0,
    "api.boerse-frankfurt.de": 1.0,
    "api.onvista.de": 1.0,
    "news.google.com": 1.0,
}

# Use fake data source (for offline development / tests)
APP_FAKE = os.environ.get("APP_FAKE", "0") == "1"
