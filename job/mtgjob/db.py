"""Acceso a la base: D1 por su API REST (producción) o SQLite local (tests y desarrollo).

D1 es SQLite, así que el mismo SQL corre en ambos.
"""
from __future__ import annotations

import sqlite3
from pathlib import Path

from .http import request_json

MAX_PARAMS = 100  # límite de parámetros por consulta en D1


class Database:
    def query(self, sql: str, params: list | tuple = ()) -> list[dict]:
        raise NotImplementedError

    def execute(self, sql: str, params: list | tuple = ()) -> None:
        self.query(sql, params)

    def upsert(self, table: str, columns: list[str], rows: list[tuple], conflict: str | None = None,
               update: list[str] | None = None) -> None:
        """INSERT de varias filas, en bloques que respetan el límite de parámetros."""
        if not rows:
            return
        per_row = len(columns)
        chunk = max(1, MAX_PARAMS // per_row)
        tail = ""
        if conflict:
            cols = update if update is not None else [c for c in columns if c not in conflict.split(",")]
            if cols:
                tail = f" ON CONFLICT({conflict}) DO UPDATE SET " + ", ".join(f"{c}=excluded.{c}" for c in cols)
            else:
                tail = f" ON CONFLICT({conflict}) DO NOTHING"
        placeholder = "(" + ",".join("?" * per_row) + ")"
        for i in range(0, len(rows), chunk):
            part = rows[i:i + chunk]
            sql = f"INSERT INTO {table} ({','.join(columns)}) VALUES " + ",".join([placeholder] * len(part)) + tail
            self.execute(sql, [v for row in part for v in row])


class LocalDB(Database):
    def __init__(self, path: str = ":memory:", migrations: Path | None = None):
        self.conn = sqlite3.connect(path)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON")
        if migrations:
            for f in sorted(Path(migrations).glob("*.sql")):
                self.conn.executescript(f.read_text())

    def query(self, sql, params=()):
        cur = self.conn.execute(sql, list(params))
        rows = [dict(r) for r in cur.fetchall()] if cur.description else []
        self.conn.commit()
        return rows


# Tope de filas escritas por corrida del job. D1 gratis permite 100.000 al día; una corrida normal escribe unos cientos.
WRITE_BUDGET = 30_000


class D1(Database):
    rows_written = 0
    rows_read = 0
    stopped = False

    def __init__(self, account_id: str, database_id: str, token: str):
        self.url = (f"https://api.cloudflare.com/client/v4/accounts/{account_id}"
                    f"/d1/database/{database_id}/query")
        self.headers = {"Authorization": f"Bearer {token}"}

    def query(self, sql, params=()):
        res = request_json(self.url, method="POST", body={"sql": sql, "params": list(params)},
                           headers=self.headers, min_interval=0.02)
        if not res or not res.get("success"):
            raise RuntimeError(f"D1 rechazó la consulta: {res and res.get('errors')}")
        out = res["result"][-1] if res.get("result") else {}
        meta = out.get("meta") or {}
        self.rows_written += int(meta.get("rows_written") or 0)
        self.rows_read += int(meta.get("rows_read") or 0)
        if self.rows_written > WRITE_BUDGET and not self.stopped:
            self.stopped = True  # avisa una vez; después solo se deja registrar el fin de la corrida
            raise RuntimeError(f"El job se detuvo: escribió {self.rows_written} filas, más que el tope de {WRITE_BUDGET} "
                               "por corrida (cuida el límite diario gratis de D1). Revisa qué paso escribe tanto.")
        return out.get("results", []) or []
