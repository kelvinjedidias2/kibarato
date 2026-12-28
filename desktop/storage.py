"""SQLite local: outbox durável e saldo provisório em centavos inteiros."""
from contextlib import contextmanager
from datetime import datetime, timezone
from decimal import Decimal, DecimalException
import json
import os
from pathlib import Path
import sqlite3
from uuid import UUID, uuid4
from .client import Conflict, SyncError, origin

MAX_CENTS=999999999999999999


def money_cents(text):
    try:
        value=Decimal(text.strip().replace(",","."))
        cents=value*100
        if not value.is_finite() or not 0<=cents<=MAX_CENTS or cents!=cents.to_integral_value():
            raise ValueError
        return int(cents)
    except (DecimalException,ValueError,AttributeError):
        raise ValueError("Informe um valor monetário não negativo com até duas casas decimais.") from None


def integer(value,minimum,maximum):
    return type(value) is int and minimum<=value<=maximum


class LocalERP:
    def __init__(self, path):
        self.path=Path(path)
        self.path.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
        with self.connect() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS profile (id INTEGER PRIMARY KEY CHECK(id=1), origin TEXT NOT NULL,
                device_id TEXT NOT NULL, store_id INTEGER NOT NULL, store_name TEXT NOT NULL,
                operator TEXT NOT NULL, session_id INTEGER, captured_at TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS offers (id INTEGER PRIMARY KEY, name TEXT NOT NULL,
                price_cents INTEGER NOT NULL CHECK(price_cents>=0), stock INTEGER NOT NULL CHECK(stock>=0));
            CREATE TABLE IF NOT EXISTS sales (id TEXT PRIMARY KEY, payload TEXT NOT NULL,
                status TEXT NOT NULL CHECK(status IN ('pending','conflict','accepted','synced')),
                error TEXT NOT NULL DEFAULT '', order_id TEXT);
            CREATE TABLE IF NOT EXISTS sale_items (sale_id TEXT NOT NULL REFERENCES sales(id),
                offer_id INTEGER NOT NULL, quantity INTEGER NOT NULL CHECK(quantity>0),
                PRIMARY KEY(sale_id,offer_id));
            """)
        if os.name=="posix":
            self.path.chmod(0o600)

    @contextmanager
    def connect(self):
        db=sqlite3.connect(self.path,timeout=10)
        db.row_factory=sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        try:
            with db:
                yield db
        finally:
            db.close()

    def profile(self):
        with self.connect() as db:
            row=db.execute("SELECT * FROM profile WHERE id=1").fetchone()
            return dict(row) if row else None

    @staticmethod
    def available(db):
        return db.execute("""
            SELECT o.id,o.name,o.price_cents,o.stock,
            MAX(0,o.stock-COALESCE((SELECT SUM(i.quantity) FROM sale_items i JOIN sales s ON s.id=i.sale_id
                WHERE i.offer_id=o.id AND s.status!='synced'),0)) AS available
            FROM offers o ORDER BY o.name,o.id
        """).fetchall()

    def offers(self):
        with self.connect() as db:
            return [dict(r) for r in self.available(db)]

    def sales(self):
        with self.connect() as db:
            return [dict(r) for r in db.execute("SELECT * FROM sales ORDER BY rowid DESC")]

    @staticmethod
    def validate_snapshot(data):
        try:
            if not isinstance(data,dict) or data["version"]!=1:
                raise ValueError
            UUID(data["device_id"])
            if not integer(data["store_id"],1,2**63-1) or (data["session_id"] is not None and not integer(data["session_id"],1,2**63-1)):
                raise ValueError
            for k in ("store_name","operator","captured_at"):
                if not isinstance(data[k],str) or not data[k]:
                    raise ValueError
            if datetime.fromisoformat(data["captured_at"]).utcoffset() is None:
                raise ValueError
            if not isinstance(data["offers"],list):
                raise ValueError
            seen=set()
            for row in data["offers"]:
                if (not integer(row["id"],1,2**63-1) or row["id"] in seen or not isinstance(row["name"],str)
                    or not integer(row["price_cents"],0,9999999999) or not integer(row["stock"],0,2**31-1)):
                    raise ValueError
                seen.add(row["id"])
        except (KeyError,TypeError,ValueError,AttributeError,OverflowError):
            raise SyncError("Catálogo inválido ou incompatível.") from None

    @classmethod
    def verify_identity(cls,db,data,base):
        cls.validate_snapshot(data)
        old=db.execute("SELECT * FROM profile WHERE id=1").fetchone()
        if old and (old["origin"]!=base or old["device_id"]!=data["device_id"] or old["store_id"]!=data["store_id"]):
            raise SyncError("Este banco pertence a outro dispositivo/servidor. Use um banco novo, não sobrescreva o histórico.")

    @classmethod
    def apply_snapshot(cls,db,data,base):
        cls.verify_identity(db,data,base)
        db.execute("INSERT OR REPLACE INTO profile VALUES (1,?,?,?,?,?,?,?)",
                   (base,data["device_id"],data["store_id"],data["store_name"],data["operator"],data["session_id"],data["captured_at"]))
        db.execute("DELETE FROM offers")
        db.executemany("INSERT INTO offers VALUES (?,?,?,?)",
                       [(r["id"],r["name"],r["price_cents"],r["stock"]) for r in data["offers"]])
        # Só uma captura posterior às confirmações incorpora essas vendas ao saldo central.
        db.execute("UPDATE sales SET status='synced' WHERE status='accepted'")

    def record(self,basket,method,received_cents=None,expected_total=None):
        if (not isinstance(basket,dict) or not 1<=len(basket)<=30
                or any(not integer(k,1,2**63-1) or not integer(v,1,999) for k,v in basket.items())):
            raise ValueError("Carrinho inválido.")
        if method not in ("cash","pix","card"):
            raise ValueError("Forma de pagamento inválida.")
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            profile=db.execute("SELECT * FROM profile").fetchone()
            if not profile or profile["session_id"] is None:
                raise ValueError("Abra um caixa no servidor e sincronize antes de trabalhar offline.")
            if db.execute("SELECT 1 FROM sales WHERE status='conflict' LIMIT 1").fetchone():
                raise ValueError("Há conflitos pendentes. Revise-os antes de novas vendas.")
            offers={r["id"]:r for r in self.available(db)}
            if any(k not in offers or qty>offers[k]["available"] for k,qty in basket.items()):
                raise ValueError("Saldo local insuficiente.")
            items=[{"offer_id":k,"quantity":qty,"unit_cents":offers[k]["price_cents"]} for k,qty in sorted(basket.items())]
            total=sum(r["quantity"]*r["unit_cents"] for r in items)
            if expected_total is not None and expected_total!=total:
                raise ValueError("Total local mudou; confira os preços.")
            if not integer(total,0,MAX_CENTS):
                raise ValueError("Total inválido.")
            if method=="cash":
                if not integer(received_cents,total,MAX_CENTS):
                    raise ValueError("Dinheiro entregue insuficiente.")
            elif received_cents is not None:
                raise ValueError("Valor entregue só se aplica a dinheiro.")
            key=str(uuid4())
            payload={"id":key,"session_id":profile["session_id"],"created_at":datetime.now(timezone.utc).isoformat(),
                     "items":items,"method":method,"received_cents":received_cents}
            db.execute("INSERT INTO sales(id,payload,status) VALUES (?,?,'pending')",(key,json.dumps(payload)))
            db.executemany("INSERT INTO sale_items VALUES (?,?,?)",[(key,k,v) for k,v in basket.items()])
            return payload

    def synchronize(self,api,retry_conflicts=False):
        """Um lote de até 100; serialize instâncias locais e conserve confirmações parciais."""
        base=origin(api.base)
        failures=[]
        accepted=0
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            bound=db.execute("SELECT origin FROM profile WHERE id=1").fetchone()
            if bound and bound["origin"]!=base:
                raise SyncError("Origem diferente do banco vinculado; nenhuma credencial enviada.")
            first=api.catalog()
            self.verify_identity(db,first,base)
            statuses=("pending","conflict" if retry_conflicts else "pending")
            blocked=db.execute("SELECT 1 FROM sales WHERE status='conflict' LIMIT 1").fetchone()
            if blocked and not retry_conflicts:
                rows=[]
                failures.append("Conflitos pendentes: revisão humana necessária antes de reenviar.")
            else:
                rows=db.execute("SELECT * FROM sales WHERE status IN (?,?) ORDER BY rowid LIMIT 100",statuses).fetchall()
            for row in rows:
                try:
                    result=api.send(json.loads(row["payload"]))
                    if (not isinstance(result,dict) or result.get("accepted") is not True
                        or result.get("id")!=row["id"]):
                        raise SyncError("Confirmação inválida.")
                    try:
                        UUID(result.get("order_id"))
                    except (ValueError,TypeError,AttributeError):
                        raise SyncError("Confirmação inválida.") from None
                    db.execute("UPDATE sales SET status='accepted',error='',order_id=? WHERE id=?",(result["order_id"],row["id"]))
                    accepted+=1
                except Conflict as exc:
                    db.execute("UPDATE sales SET status='conflict',error=? WHERE id=?",(str(exc)[:300],row["id"]))
                    # Pare na primeira divergência para não alterar a ordem de vendas.
                    failures.append(str(exc))
                    break
                except SyncError as exc:
                    failures.append(str(exc))
                    break
            try:
                fresh=api.catalog()
                self.apply_snapshot(db,fresh,base)
            except SyncError as exc:
                # As confirmações já recebidas ficam em accepted e ainda reservam saldo.
                failures.append(str(exc))
            return {"accepted":accepted,"notices":failures}
