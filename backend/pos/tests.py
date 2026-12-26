from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from threading import Barrier
from unittest import skipUnless
from unittest.mock import patch
from uuid import uuid4

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import connection, connections, IntegrityError, transaction
from django.test import Client, TestCase, TransactionTestCase
from django.urls import reverse

from fiscal.models import OrderFiscalContext
from orders.models import Order
from orders.services import checkout_web
from products.models import Category, Product
from stores.models import Network, Store, StoreProduct, StoreMembership
from .models import CashSession, Payment
from .services import open_cash, checkout_pos, close_cash, cash_summary


def setup_data():
    users = get_user_model().objects
    owner = users.create_user("owner")
    cashier = users.create_user("cashier")
    other = users.create_user("other")
    second = users.create_user("second")
    store = Store.objects.create(network=Network.objects.create(name="Rede", owner=owner), name="Centro", slug="centro", public=True)
    outside = Store.objects.create(network=Network.objects.create(name="Outra", owner=other), name="Fora", slug="fora", public=True)
    for user in (cashier, second):
        StoreMembership.objects.create(store=store, user=user, role="cashier")
    category = Category.objects.create(name="Mercearia")
    product = Product.objects.create(category=category, name="Arroz", price=8)
    offer = StoreProduct.objects.create(store=store, product=product, price=Decimal("12.30"), stock=5)
    alien = StoreProduct.objects.create(store=outside, product=product, price=9, stock=6)
    return owner, cashier, other, second, store, outside, offer, alien


class PosTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.owner, cls.cashier, cls.other, cls.second, cls.store, cls.outside, cls.offer, cls.alien = setup_data()

    def setUp(self):
        self.session = open_cash(store_id=self.store.pk, actor=self.cashier, opening_cash=Decimal("50"))
        self.token = uuid4()

    def buy(self, **kwargs):
        args = dict(store_id=self.store.pk, session_id=self.session.pk, actor=self.cashier,
                    request_id=self.token, basket={self.offer.pk:2}, method="cash",
                    expected_total=Decimal("24.60"), cash_received=Decimal("30"))
        args.update(kwargs)
        return checkout_pos(**args)

    def test_cash_sale_history_stock_and_fiscal(self):
        order = self.buy()
        self.offer.refresh_from_db()
        self.assertEqual(self.offer.stock, 3)
        self.assertEqual(order.channel, Order.Channel.POS)
        self.assertEqual(order.total, Decimal("24.60"))
        self.assertEqual(order.pos_payment.change, Decimal("5.40"))
        self.assertEqual(order.lines.get().unit_price, Decimal("12.30"))
        self.assertEqual(self.offer.movements.count(), 1)
        self.assertTrue(OrderFiscalContext.objects.filter(order=order).exists())
        self.assertEqual(cash_summary(self.session)["expected"], Decimal("74.60"))

    def test_retry_no_duplicate_and_changed_payload_refused(self):
        order = self.buy()
        self.assertEqual(self.buy().pk, order.pk)
        with self.assertRaises(ValidationError):
            self.buy(basket={self.offer.pk:1}, expected_total=Decimal("12.30"))
        with self.assertRaises(ValidationError):
            self.buy(cash_received=Decimal("40"))
        close_cash(store_id=self.store.pk, session_id=self.session.pk, actor=self.cashier, counted_cash=Decimal("74.60"))
        self.assertEqual(self.buy().pk, order.pk)
        self.assertEqual(Order.objects.count(), 1)
        self.assertEqual(Payment.objects.count(), 1)
        self.assertEqual(self.offer.movements.count(), 1)

    def test_non_cash_and_close_difference(self):
        self.buy(method="pix", cash_received=None)
        self.buy(request_id=uuid4(), method="card", cash_received=None, basket={self.offer.pk:1}, expected_total=Decimal("12.30"))
        closed = close_cash(store_id=self.store.pk, session_id=self.session.pk, actor=self.cashier, counted_cash=Decimal("49.99"))
        self.assertEqual(closed.expected_cash, Decimal("50.00"))
        self.assertEqual(closed.difference, Decimal("-0.01"))
        self.assertEqual(cash_summary(closed)["total"], Decimal("36.90"))
        with self.assertRaises(ValidationError):
            self.buy(request_id=uuid4())
        with self.assertRaises(ValidationError):
            close_cash(store_id=self.store.pk, session_id=self.session.pk, actor=self.cashier, counted_cash=Decimal("50"))
        self.assertNotEqual(open_cash(store_id=self.store.pk, actor=self.cashier, opening_cash=Decimal("0")).pk, closed.pk)

    def test_double_open_and_access(self):
        with self.assertRaises(ValidationError):
            open_cash(store_id=self.store.pk, actor=self.cashier, opening_cash=Decimal("0"))
        with self.assertRaises(ValidationError):
            open_cash(store_id=self.store.pk, actor=self.other, opening_cash=Decimal("0"))
        with self.assertRaises(ValidationError):
            self.buy(actor=self.second)
        with self.assertRaises(ValidationError):
            close_cash(store_id=self.store.pk, session_id=self.session.pk, actor=self.owner, counted_cash=Decimal("50"))
        with self.assertRaises(IntegrityError), transaction.atomic():
            CashSession.objects.create(store=self.store, operator=self.cashier, opening_cash=Decimal("0"))

    def test_invalid_price_cash_and_foreign_offer_rollback(self):
        for kwargs in [
            dict(expected_total=Decimal("0.01")), dict(cash_received=Decimal("10")),
            dict(basket={self.alien.pk:1}, expected_total=Decimal("9")),
            dict(basket={self.offer.pk:6}, expected_total=Decimal("73.80"), cash_received=Decimal("100")),
            dict(method="card"), dict(expected_total=Decimal("24.601")), dict(cash_received=Decimal("NaN")),
        ]:
            with self.subTest(kwargs=kwargs), self.assertRaises(ValidationError):
                self.buy(**kwargs)
        self.offer.refresh_from_db()
        self.assertEqual(self.offer.stock, 5)
        self.assertEqual(Order.objects.count(), 0)
        self.assertEqual(Payment.objects.count(), 0)
        self.assertEqual(self.offer.movements.count(), 0)

    def test_multi_item_failure_rolls_back_first_line(self):
        product = Product.objects.create(category=self.offer.product.category, name="Feijão", price=2)
        empty = StoreProduct.objects.create(store=self.store, product=product, price=2, stock=0)
        with self.assertRaises(ValidationError):
            self.buy(basket={self.offer.pk:1, empty.pk:1}, expected_total=Decimal("14.30"))
        self.offer.refresh_from_db()
        self.assertEqual(self.offer.stock, 5)
        self.assertEqual(Order.objects.count(), 0)

    def test_fiscal_failure_rolls_back(self):
        with patch("pos.services.capture_order_context", side_effect=ValidationError("falha")):
            with self.assertRaises(ValidationError):
                self.buy()
        self.offer.refresh_from_db()
        self.assertEqual(self.offer.stock, 5)
        self.assertEqual(Order.objects.count(), 0)
        self.assertEqual(Payment.objects.count(), 0)

    def test_web_and_pos_share_stock_and_uuid(self):
        web = checkout_web(store_id=self.store.pk, request_id=self.token, basket={self.offer.pk:4})
        with self.assertRaises(ValidationError):
            self.buy()
        with self.assertRaises(ValidationError):
            self.buy(request_id=uuid4())
        self.assertEqual(Order.objects.get().pk, web.pk)
        self.offer.refresh_from_db()
        self.assertEqual(self.offer.stock, 1)

    def test_private_store_and_revocation(self):
        Store.objects.filter(pk=self.store.pk).update(public=False)
        self.buy()
        StoreMembership.objects.filter(store=self.store, user=self.cashier).update(active=False)
        with self.assertRaises(ValidationError):
            self.buy(request_id=uuid4())

    def test_http_sale_and_receipt_authorization(self):
        self.client.force_login(self.cashier)
        home = reverse("pos-home", args=[self.store.slug])
        sale = reverse("pos-sale", args=[self.store.slug, self.session.pk])
        self.assertContains(self.client.get(home), "Seu caixa está aberto")
        self.assertContains(self.client.get(sale), "Arroz")
        response = self.client.post(sale, {"request_id":str(self.token), "method":"cash",
            "expected_total":"24.60", "cash_received":"30", "offer":[self.offer.pk], "quantity":[2]})
        order = Order.objects.get()
        receipt = reverse("pos-receipt", args=[self.store.slug, order.pk])
        self.assertRedirects(response, receipt)
        self.assertContains(self.client.get(receipt), "Sem valor fiscal")
        detail = reverse("pos-session", args=[self.store.slug, self.session.pk])
        self.assertContains(self.client.get(detail), "Resumo do caixa")
        for user in (self.second, self.other):
            self.client.force_login(user)
            self.assertEqual(self.client.get(receipt).status_code, 404)
            self.assertEqual(self.client.get(detail).status_code, 404)
            self.assertEqual(self.client.get(sale).status_code, 404)
        self.client.force_login(self.owner)
        self.assertContains(self.client.get(receipt), "Sem valor fiscal")
        self.assertContains(self.client.get(detail), "Resumo do caixa")
        self.assertEqual(self.client.get(sale).status_code, 404)

    def test_csrf_and_invalid_duplicate_lines(self):
        sale = reverse("pos-sale", args=[self.store.slug, self.session.pk])
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.cashier)
        self.assertEqual(client.post(sale, {}).status_code, 403)
        self.client.force_login(self.cashier)
        response = self.client.post(sale, {"request_id":str(self.token), "method":"cash",
            "expected_total":"24.60", "cash_received":"30", "offer":[self.offer.pk,self.offer.pk], "quantity":[1,1]})
        self.assertContains(response, "produto repetido")
        self.assertEqual(Order.objects.count(), 0)

    def test_open_and_close_views(self):
        self.client.force_login(self.second)
        home = reverse("pos-home", args=[self.store.slug])
        response = self.client.post(home, {"opening_cash":"10.00"})
        session = CashSession.objects.get(operator=self.second)
        self.assertRedirects(response, reverse("pos-sale", args=[self.store.slug, session.pk]))
        close = reverse("pos-close", args=[self.store.slug, session.pk])
        self.assertContains(self.client.get(close), "Fechar caixa")
        self.assertRedirects(self.client.post(close, {"counted_cash":"10.00"}), reverse("pos-session", args=[self.store.slug,session.pk]))
        session.refresh_from_db()
        self.assertEqual(session.difference, Decimal("0.00"))


@skipUnless(connection.vendor == "postgresql", "Requer PostgreSQL real")
class PosConcurrencyTests(TransactionTestCase):
    def test_web_and_pos_compete_for_last_unit(self):
        _, cashier, _, _, store, _, offer, _ = setup_data()
        StoreProduct.objects.filter(pk=offer.pk).update(stock=1)
        session = open_cash(store_id=store.pk, actor=cashier, opening_cash=Decimal("0"))
        barrier = Barrier(2, timeout=10)
        def worker(channel):
            try:
                barrier.wait()
                if channel == "pos":
                    checkout_pos(store_id=store.pk, session_id=session.pk, actor=cashier,
                                 request_id=uuid4(), basket={offer.pk:1}, method="card", expected_total=Decimal("12.30"))
                else:
                    checkout_web(store_id=store.pk, request_id=uuid4(), basket={offer.pk:1})
                return "accepted"
            except ValidationError:
                return "refused"
            finally:
                connections.close_all()
        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertCountEqual(list(pool.map(worker, ["web", "pos"])), ["accepted", "refused"])
        offer.refresh_from_db()
        self.assertEqual(offer.stock, 0)
        self.assertEqual(Order.objects.count(), 1)
        self.assertEqual(offer.movements.count(), 1)
        self.assertEqual(OrderFiscalContext.objects.count(), 1)
