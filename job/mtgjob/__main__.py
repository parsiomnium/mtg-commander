"""CLI del job.

  python -m mtgjob run                      # job diario completo contra D1
  python -m mtgjob seed archivo.txt ... --principal kwia-vigorbloom
  python -m mtgjob run --local dev.sqlite   # contra una base SQLite local

Variables para D1: CLOUDFLARE_ACCOUNT_ID, CLOUDFLARE_API_TOKEN, D1_DATABASE_ID.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .config import env
from .db import D1, LocalDB
from .pipeline import Pipeline
from .seed import seed

MIGRATIONS = Path(__file__).resolve().parents[2] / "db" / "migrations"


def open_db(local: str | None):
    if local:
        fresh = not Path(local).exists()
        return LocalDB(local, MIGRATIONS if fresh else None)
    return D1(env("CLOUDFLARE_ACCOUNT_ID"), env("D1_DATABASE_ID"), env("CLOUDFLARE_API_TOKEN"))


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="mtgjob")
    p.add_argument("--local", help="ruta a una base SQLite local en vez de D1")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("run", help="job diario completo")
    s = sub.add_parser("seed", help="carga mazos desde archivos de texto")
    s.add_argument("files", nargs="+")
    s.add_argument("--principal", nargs="*", default=[], help="slugs de mazos de nivel Principal")
    args = p.parse_args(argv)
    db = open_db(args.local)
    if args.cmd == "seed":
        for r in seed(db, args.files, args.principal):
            print(r)
        return 0
    return 0 if Pipeline(db).run() else 1


if __name__ == "__main__":
    sys.exit(main())
