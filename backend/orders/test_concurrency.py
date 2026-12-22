"""Só PostgreSQL oferece a semântica de bloqueio que queremos comprovar."""
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from unittest import skipUnless
from uuid import uuid4

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import connection, connections
from django.test import TransactionTestCase

from products.models import Category, Product
from stores.models import Network, Store, StoreProduct
from .models import Order
from .services import checkout_web


@skipUnless(connection.vendor == "postgresql", "Requer PostgreSQL real")
class ConcurrentCheckoutTests(TransactionTestCase):
    def test_two_buyers_last_unit(self):
        owner = get_user_model().objects.create_user("seller")
        store = Store.objects.create(network=Network.objects.create(owner=owner,name="Rede"),
                                     name="Centro",slug="centro",public=True)
        product = Product.objects.create(category=Category.objects.create(name="Categoria"),name="Arroz",price=5)
        offer = StoreProduct.objects.create(store=store,product=product,price=5,stock=1)
        barrier = Barrier(2, timeout=10)

        def buyer():
            try:
                barrier.wait()
                checkout_web(store_id=store.pk,request_id=uuid4(),basket={offer.pk:1})
                return "accepted"
            except ValidationError:
                return "refused"
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(lambda _: buyer(), range(2)))
        self.assertCountEqual(results, ["accepted", "refused"])
        offer.refresh_from_db()
        self.assertEqual(offer.stock,0)
        self.assertEqual(Order.objects.count(),1)
        self.assertEqual(offer.movements.count(),1)
