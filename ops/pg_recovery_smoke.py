"""CI only: test real pg_dump/pg_restore against the disposable PostgreSQL service."""
import argparse
from datetime import datetime, timezone
import os
from pathlib import Path
import sys
import tempfile
from uuid import uuid4

import psycopg
from psycopg import sql
from .backup import BackupError, Postgres

ROOT=Path(__file__).resolve().parents[1]


def contents(database):
    with psycopg.connect(dbname=database,user=os.environ["POSTGRES_USER"],
            password=os.environ["POSTGRES_PASSWORD"],host=os.environ["POSTGRES_HOST"],
            port=os.environ["POSTGRES_PORT"]) as conn:
        tables=conn.execute("SELECT tablename FROM pg_tables WHERE schemaname='public' ORDER BY tablename").fetchall()
        data={}
        for (table,) in tables:
            query=sql.SQL("SELECT row_to_json(t)::text FROM {} t ORDER BY row_to_json(t)::text").format(sql.Identifier("public",table))
            data[table]=conn.execute(query).fetchall()
        return data


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--container",required=True)
    args=parser.parse_args()
    # Hard-coded CI identifiers, no real deployment or destructive operations.
    if os.environ.get("POSTGRES_DB")!="kibarato_ci" or os.environ.get("GITHUB_ACTIONS")!="true":
        raise SystemExit("Execute apenas na CI descartável.")
    sys.path.insert(0,str(ROOT/"backend"))
    import django
    django.setup()
    from sync.tests import setup
    from sync.services import submit
    store,cashier,offer,foreign,session,device,token=setup()
    order=submit(device,{"id":str(uuid4()),"session_id":session.pk,"created_at":datetime.now(timezone.utc).isoformat(),
                         "items":[{"offer_id":offer.pk,"quantity":1,"unit_cents":1230}],"method":"card","received_cents":None})
    assert order.offline_submission and order.fiscal_context
    before=contents("kibarato_ci")
    pg=Postgres(os.environ["POSTGRES_USER"],container=args.container)
    with tempfile.TemporaryDirectory() as temp:
        path=Path(temp)/"central.dump"
        pg.backup("kibarato_ci",path)
        pg.restore(path,"kibarato_recovery_ci")
        after=contents("kibarato_recovery_ci")
        assert before==after,"Dados restaurados divergentes"
        for target in ("kibarato_ci","kibarato_recovery_ci"):
            try:
                pg.restore(path,target)
            except BackupError:
                pass
            else:
                raise AssertionError("Restauração em banco existente não foi recusada.")
        assert contents("kibarato_ci")==before
        assert contents("kibarato_recovery_ci")==after
    print(f"RESTORE OK: {len(before)} tabelas comparadas, incluindo venda offline, estoque, caixa e fiscal; origem intacta.")


if __name__=="__main__":
    main()
