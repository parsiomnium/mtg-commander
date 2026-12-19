"""CLI del job.

  python -m mtgjob run                      # job diario completo contra D1
  python -m mtgjob seed archivo.txt ... --principal kwia-vigorbloom
  python -m mtgjob run --local dev.sqlite   # contra una base SQLite local
  python -m mtgjob tokens --out tokens      # fichas de cada mazo para Moxfield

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
    import os
    from .http import request_json
    account, token = env("CLOUDFLARE_ACCOUNT_ID"), env("CLOUDFLARE_API_TOKEN")
    db_id = os.environ.get("D1_DATABASE_ID") or ""
    if not db_id:  # busca la base "mtg" por nombre
        res = request_json(f"https://api.cloudflare.com/client/v4/accounts/{account}/d1/database?name=mtg",
                           headers={"Authorization": f"Bearer {token}"})
        found = [d for d in (res or {}).get("result", []) if d.get("name") == "mtg"]
        if not found:
            raise SystemExit("No existe la base D1 'mtg': corre primero el workflow Publicar web")
        db_id = found[0]["uuid"]
    return D1(account, db_id, token)


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="mtgjob")
    p.add_argument("--local", help="ruta a una base SQLite local en vez de D1")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("run", help="job diario completo")
    s = sub.add_parser("seed", help="carga mazos desde archivos de texto")
    s.add_argument("files", nargs="+")
    s.add_argument("--principal", nargs="*", default=[], help="slugs de mazos de nivel Principal")
    rv = sub.add_parser("revisiones", help="carga las revisiones de Claude de revisiones/*.json")
    rv.add_argument("folder", nargs="?", default=str(Path(__file__).resolve().parents[2] / "revisiones"))
    lp = sub.add_parser("lotes", help="crea los lotes pendientes de lotes/*.json (carga de colección desde fotos)")
    lp.add_argument("folder", nargs="?", default=str(Path(__file__).resolve().parents[2] / "lotes"))
    cp = sub.add_parser("compras", help="cambia el estado de cartas de la lista de compras (una por línea)")
    cp.add_argument("--estado", required=True)
    cp.add_argument("--usuario", default="jaz")
    cp.add_argument("--cartas", required=True, help="una carta por línea, en inglés o con el nombre impreso en español")
    mp = sub.add_parser("mazo", help="agrega o saca cartas de un mazo (como la web)")
    mp.add_argument("--mazo", required=True)
    mp.add_argument("--usuario", default="jaz")
    mp.add_argument("--entra", default="", help="una carta por línea")
    mp.add_argument("--sale", default="", help="una carta por línea")
    mp.add_argument("--nota", default="Cambio pedido por chat")
    mp.add_argument("--reemplazar", action="store_true", help="la lista de --entra pasa a ser el mazo completo")
    pn = sub.add_parser("precon-nuevo", help="crea un mazo en un perfil desde un precon oficial (MTGJSON)")
    pn.add_argument("--usuario", required=True)
    pn.add_argument("--buscar", required=True, help="parte del nombre del precon")
    pn.add_argument("--archivo", default="", help="fileName de MTGJSON, si hay varios que calzan")
    mn = sub.add_parser("mazo-nuevo", help="crea un mazo en un perfil desde una lista de texto (la primera línea es la insignia)")
    mn.add_argument("--usuario", required=True)
    mn.add_argument("--nombre", required=True)
    mn.add_argument("--lista", required=True, help="archivo de texto con «cantidad carta» por línea")
    sub.add_parser("pendiente", help="¿alguien pidió un análisis desde la web después del último job? (si/no)")
    t = sub.add_parser("tokens", help="lista de fichas por mazo, para Moxfield (solo lee la base)")
    t.add_argument("--out", default="tokens")
    args = p.parse_args(argv)
    db = open_db(args.local)
    if args.cmd == "seed":
        for r in seed(db, args.files, args.principal):
            print(r)
        return 0
    if args.cmd == "revisiones":
        from .revisiones import import_dir as rv_import
        pipe = Pipeline(db)
        rv_import(pipe, args.folder)
        print("\n".join(pipe.messages) or "Sin revisiones nuevas")
        return 0
    if args.cmd == "lotes":
        from .lotes import import_dir
        pipe = Pipeline(db)
        n = import_dir(pipe, args.folder)
        print("\n".join(pipe.messages) or "Sin lotes nuevos")
        print(f"Lotes creados: {n}")
        return 0
    if args.cmd == "compras":
        from .compras import set_status
        print("\n".join(set_status(Pipeline(db), args.usuario, args.estado, args.cartas.splitlines())))
        return 0
    if args.cmd == "mazo-nuevo":
        from .mazo_nuevo import mazo_nuevo
        print("\n".join(mazo_nuevo(Pipeline(db), args.usuario, args.nombre, args.lista)))
        return 0
    if args.cmd == "precon-nuevo":
        from .precon_nuevo import precon_nuevo
        print("\n".join(precon_nuevo(Pipeline(db), args.usuario, args.buscar, args.archivo or None)))
        return 0
    if args.cmd == "mazo":
        from .mazo_editar import edit_deck
        lines = lambda t: [l.strip() for l in t.splitlines() if l.strip()]
        print("\n".join(edit_deck(Pipeline(db), args.usuario, args.mazo, lines(args.entra), lines(args.sale), args.nota, args.reemplazar)))
        return 0
    if args.cmd == "pendiente":
        req = db.query("SELECT value FROM settings WHERE key = 'analysis_requested'")
        last = db.query("SELECT MAX(started_at) AS t FROM job_runs")
        asked = (req[0]["value"] if req else "") or ""
        print("si" if asked and asked > ((last[0]["t"] if last else "") or "") else "no")
        return 0
    if args.cmd == "tokens":
        from .tokens import build
        print(build(Pipeline(db).load_decks(), Path(args.out)))
        return 0
    return 0 if Pipeline(db).run() else 1


if __name__ == "__main__":
    sys.exit(main())
