from copy import deepcopy
from pathlib import Path
import tempfile
import unittest
from uuid import uuid4

from .client import Conflict, SyncError, origin
from .storage import LocalERP, money_cents


class FakeAPI:
    base="http://127.0.0.1:8000"
    def __init__(self):
        self.data={"version":1,"device_id":str(uuid4()),"store_id":1,"store_name":"Demo","operator":"caixa",
                   "session_id":1,"captured_at":"2026-12-28T12:00:00+00:00",
                   "offers":[{"id":1,"name":"Arroz","price_cents":1230,"stock":5}]}
        self.committed={}
        self.fail_after_send=False
        self.lose_ack=False
        self.conflict=False
        self.sends=0
    def catalog(self):
        if self.fail_after_send and self.sends:raise SyncError("Rede caiu.")
        return deepcopy(self.data)
    def send(self,payload):
        self.sends+=1
        if self.conflict:raise Conflict("Conflito de preço.")
        if payload["id"] not in self.committed:
            self.data["offers"][0]["stock"]-=payload["items"][0]["quantity"]
            self.committed[payload["id"]]={"id":payload["id"],"order_id":str(uuid4()),"accepted":True}
        if self.lose_ack:raise SyncError("Resposta perdida.")
        return self.committed[payload["id"]]


class LocalTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)/"local.sqlite3"
        self.db=LocalERP(self.path);self.api=FakeAPI()
        self.db.synchronize(self.api)

    def test_offline_persistence_and_reservation(self):
        self.db.record({1:2},"cash",3000,2460)
        reopened=LocalERP(self.path)
        self.assertEqual(reopened.offers()[0]["available"],3)
        self.assertEqual(reopened.sales()[0]["status"],"pending")
        with self.assertRaises(ValueError):reopened.record({1:4},"card")
        self.assertEqual(reopened.synchronize(self.api)["accepted"],1)
        self.assertEqual(reopened.offers()[0]["available"],3)
        self.assertEqual(reopened.sales()[0]["status"],"synced")

    def test_missing_ack_retry_same_uuid(self):
        self.db.record({1:2},"pix")
        self.api.lose_ack=True
        self.db.synchronize(self.api)
        self.assertEqual(self.db.sales()[0]["status"],"pending")
        self.api.lose_ack=False
        self.db.synchronize(self.api)
        self.assertEqual(len(self.api.committed),1)
        self.assertEqual(self.db.offers()[0]["available"],3)

    def test_accepted_without_refresh_reserves(self):
        self.db.record({1:2},"pix")
        self.api.fail_after_send=True
        self.db.synchronize(self.api)
        self.assertEqual(self.db.sales()[0]["status"],"accepted")
        self.assertEqual(self.db.offers()[0]["available"],3)
        self.api.fail_after_send=False
        self.db.synchronize(self.api)
        self.assertEqual(self.db.sales()[0]["status"],"synced")
        self.assertEqual(self.db.offers()[0]["available"],3)

    def test_conflict_stops_and_keeps_evidence(self):
        self.db.record({1:1},"pix");self.db.record({1:1},"card")
        self.api.conflict=True;self.db.synchronize(self.api)
        self.assertEqual({r["status"] for r in self.db.sales()},{"pending","conflict"})
        with self.assertRaises(ValueError):self.db.record({1:1},"pix")
        self.api.conflict=False
        self.db.synchronize(self.api)
        self.assertEqual(self.api.sends,1)
        self.db.synchronize(self.api,retry_conflicts=True)
        self.assertEqual({r["status"] for r in self.db.sales()},{"synced"})

    def test_device_binding_and_origin(self):
        self.db.record({1:1},"card")
        other=FakeAPI()
        with self.assertRaises(SyncError):self.db.synchronize(other)
        self.assertEqual(other.sends,0)
        other.base="https://example.com"
        other.catalog=lambda: self.fail("A origem incorreta não deve receber requisição")
        with self.assertRaises(SyncError):self.db.synchronize(other)
        self.assertEqual(self.db.sales()[0]["status"],"pending")
        with self.assertRaises(SyncError):origin("http://example.com")
        with self.assertRaises(SyncError):origin("https://user:pass@example.com")
        self.assertEqual(origin("https://example.com/"),"https://example.com")

    def test_no_session_invalid_money_and_price(self):
        self.api.data["session_id"]=None;self.db.synchronize(self.api)
        with self.assertRaises(ValueError):self.db.record({1:1},"card")
        self.assertEqual(money_cents("12,30"),1230)
        for value in ("NaN","Infinity","-1","1.001"):
            with self.assertRaises(ValueError):money_cents(value)
        self.api.data["session_id"]=1;self.db.synchronize(self.api)
        with self.assertRaises(ValueError):self.db.record({1:1},"card",expected_total=1)


if __name__=="__main__":unittest.main()
