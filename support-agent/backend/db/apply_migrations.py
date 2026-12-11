"""
Apply every SQL file in db/migrations (in name order).

Run it from backend/ after seeding, every time you re-seed:
    python -m db.seed
    python -m db.apply_migrations
"""

import os
from pathlib import Path

import psycopg
from dotenv import load_dotenv

_ROOT = Path(__file__).resolve().parents[1]
for _env_path in (_ROOT / ".env", _ROOT.parent / ".env"):
    if _env_path.exists():
        load_dotenv(_env_path)
        break
load_dotenv()
DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://support:support@localhost:5432/shop")


def main():
    files = sorted((Path(__file__).parent / "migrations").glob("*.sql"))
    with psycopg.connect(DATABASE_URL) as conn:
        for path in files:
            conn.execute(path.read_text())
            print(f"applied {path.name}")
        conn.commit()


if __name__ == "__main__":
    main()
