import os
from pathlib import Path

from dotenv import load_dotenv
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

_ROOT = Path(__file__).resolve().parents[1]
for _env_path in (_ROOT / ".env", _ROOT.parent / ".env"):
    if _env_path.exists():
        load_dotenv(_env_path)
        break
load_dotenv()
pool = ConnectionPool(
    os.getenv("DATABASE_URL", "postgresql://support:support@localhost:5432/shop"),
    kwargs={"row_factory": dict_row},
    min_size=1,
    max_size=5,
)
