from decimal import Decimal
import json
import secrets
from datetime import datetime, timezone
from pathlib import Path
import subprocess
import sys
import tempfile
from uuid import uuid4

from django.contrib.auth import get_user_model
from django.test import Client, TestCase, LiveServerTestCase, override_settings
from django.urls import reverse

from orders.models import Order
from pos.services import open_cash, close_cash, checkout_pos
from products.models import Category, Product
from stores.models import Network, Store, StoreProduct, StoreMembership
from .models import SyncDevice, OfflineSubmission
from .services import digest


def setup():
    users=get_user_model().objects
    owner=users.create_user("owner"); cashier=users.create_user("cashier"); other=users.create_user("other")
    store=Store.objects.create(network=Network.objects.create(name="A",owner=owner),name="Centro",slug="centro",public=True)
    outsider=Store.objects.create(network=Network.objects.create(name="B",owner=other),name="Fora",slug="fora",public=True)
    StoreMembership.objects.create(store=store,user=cashier,role="cashier")
    category=Category.objects.create(name="Alimentos")
    product=Product.objects.create(category=category,name="Arroz",price=10)
    offer=StoreProduct.objects.create(store=store,product=product,price=Decimal("12.30"),stock=5)
    foreign=StoreProduct.objects.create(store=outsider,product=product,price=1,stock=5)
    session=open_cash(store_id=store.pk,actor=cashier,opening_cash=Decimal("50"))
    token=secrets.token_urlsafe(32)
    device=SyncDevice.objects.create(store=store,operator=cashier,label="PDV 1",token_digest=digest(token))
    return store,cashier,offer,foreign,session,device,token


class SyncTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.store,cls.cashier,cls.offer,cls.foreign,cls.session,cls.device,cls.token=setup()

    def setUp(self):
        self.auth={"HTTP_AUTHORIZATION":"Bearer "+self.token}
        self.payload={"id":str(uuid4()),"session_id":self.session.pk,"created_at":datetime.now(timezone.utc).isoformat(),
                      "items":[{"offer_id":self.offer.pk,"quantity":2,"unit_cents":1230}],"method":"cash","received_cents":3000}

    def send(self,payload=None,**kwargs):
        return self.client.post(reverse("sync-sale"),data=json.dumps(self.payload if payload is None else payload),
                                content_type="application/json",**(kwargs or self.auth),secure=True)

    def test_catalog_scoped_and_no_cookie_auth(self):
        self.client.force_login(self.cashier)
        self.assertEqual(self.client.get(reverse("sync-catalog"),secure=True).status_code,401)
        response=self.client.get(reverse("sync-catalog"),secure=True,**self.auth)
        self.assertEqual(response.status_code,200)
        result=response.json()
        self.assertEqual(result["session_id"],self.session.pk)
        self.assertEqual([r["id"] for r in result["offers"]],[self.offer.pk])
        self.assertNotIn(self.token,response.content.decode())
        self.assertTrue({"private", "no-store"}.issubset({part.strip() for part in response["Cache-Control"].split(",")}))

    def test_idempotent_sale_and_fiscal_context(self):
        response=self.send()
        self.assertEqual(response.status_code,200,response.content)
        self.assertEqual(self.send().json(),response.json())
        order=Order.objects.get()
        self.assertEqual(order.total,Decimal("24.60"))
        self.assertEqual(order.pos_payment.change,Decimal("5.40"))
        self.assertEqual(order.offline_submission.device_id,self.device.pk)
        self.assertTrue(order.fiscal_context)
        self.offer.refresh_from_db()
        self.assertEqual(self.offer.stock,3)
        self.assertEqual(self.offer.movements.count(),1)
        self.payload["received_cents"]=4000
        self.assertEqual(self.send().status_code,409)

    def test_foreign_product_session_and_stock_conflicts(self):
        self.payload["items"]=[{"offer_id":self.foreign.pk,"quantity":1,"unit_cents":100}]
        self.assertEqual(self.send().status_code,409)
        self.payload["items"]=[{"offer_id":self.offer.pk,"quantity":6,"unit_cents":1230}]
        self.payload["received_cents"]=10000
        self.assertEqual(self.send().status_code,409)
        self.payload["items"][0]["quantity"]=1
        self.payload["session_id"]=99999
        self.assertEqual(self.send().status_code,409)
        self.assertEqual(Order.objects.count(),0)
        self.assertEqual(OfflineSubmission.objects.count(),0)

    def test_unit_price_conflict_even_if_total_unchanged(self):
        p=Product.objects.create(category=self.offer.product.category,name="Feijão",price=2)
        o=StoreProduct.objects.create(store=self.store,product=p,price=Decimal("10.00"),stock=5)
        self.payload["items"]=[{"offer_id":self.offer.pk,"quantity":1,"unit_cents":1130},
                               {"offer_id":o.pk,"quantity":1,"unit_cents":1100}]
        self.assertEqual(self.send().status_code,409)
        self.assertEqual(Order.objects.count(),0)

    def test_revocation_and_membership_removal(self):
        SyncDevice.objects.filter(pk=self.device.pk).update(active=False)
        self.assertEqual(self.send().status_code,401)
        SyncDevice.objects.filter(pk=self.device.pk).update(active=True)
        StoreMembership.objects.filter(store=self.store,user=self.cashier).update(active=False)
        self.assertEqual(self.send().status_code,401)

    def test_closed_session_and_retry_after_close(self):
        self.assertEqual(self.send().status_code,200)
        close_cash(store_id=self.store.pk,session_id=self.session.pk,actor=self.cashier,counted_cash=Decimal("74.60"))
        self.assertEqual(self.send().status_code,200)
        self.payload["id"]=str(uuid4())
        self.assertEqual(self.send().status_code,409)
        self.assertEqual(Order.objects.count(),1)

    def test_cross_device_uuid_and_existing_online_uuid(self):
        self.assertEqual(self.send().status_code,200)
        token=secrets.token_urlsafe(32)
        SyncDevice.objects.create(store=self.store,operator=self.cashier,label="Outro",token_digest=digest(token))
        self.assertEqual(self.send(HTTP_AUTHORIZATION="Bearer "+token).status_code,409)
        request_id=uuid4()
        checkout_pos(store_id=self.store.pk,session_id=self.session.pk,actor=self.cashier,request_id=request_id,
                     basket={self.offer.pk:1},method="card",expected_total=Decimal("12.30"))
        self.payload["id"]=str(request_id)
        self.assertEqual(self.send().status_code,409)

    def test_malformed_oversize_and_csrf_boundary(self):
        self.payload["items"][0]["quantity"]=True
        self.assertEqual(self.send().status_code,400)
        self.assertEqual(self.client.post(reverse("sync-sale"),data="x"*33000,content_type="application/json",secure=True,**self.auth).status_code,413)
        strict=Client(enforce_csrf_checks=True)
        strict.force_login(self.cashier)
        self.assertEqual(strict.post(reverse("sync-sale"),data="{}",content_type="application/json",secure=True).status_code,401)
        self.payload["items"][0]["quantity"]=1
        self.assertEqual(strict.post(reverse("sync-sale"),data=json.dumps(self.payload),content_type="application/json",secure=True,**self.auth).status_code,200)


@override_settings(DEBUG=True, SECURE_SSL_REDIRECT=False)
class DesktopLiveTest(LiveServerTestCase):
    def test_end_to_end_real_http_and_sqlite(self):
        # Processo desktop independente, sem dependência Django instalada no cliente.
        store,cashier,offer,foreign,session,device,token=setup()
        root=Path(__file__).resolve().parents[2]
        with tempfile.TemporaryDirectory() as temp:
            script="""import sys
from desktop.storage import LocalERP
from desktop.client import API
db=LocalERP(sys.argv[1]); api=API(sys.argv[2],sys.argv[3])
assert not db.synchronize(api)['notices']
db.record({int(sys.argv[4]):2},'cash',3000,2460)
db=LocalERP(sys.argv[1])
assert db.sales()[0]['status']=='pending'
assert db.synchronize(api)['accepted']==1
assert db.sales()[0]['status']=='synced'
assert db.offers()[0]['available']==3
assert db.synchronize(api)['accepted']==0
"""
            result=subprocess.run([sys.executable,"-c",script,str(Path(temp)/"local.sqlite3"),
                self.live_server_url,token,str(offer.pk)],cwd=root,capture_output=True,text=True,timeout=40)
            self.assertEqual(result.returncode,0,result.stderr)
        offer.refresh_from_db()
        self.assertEqual(offer.stock,3)
        self.assertEqual(Order.objects.count(),1)
        self.assertEqual(OfflineSubmission.objects.count(),1)
