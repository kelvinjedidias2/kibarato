from datetime import timedelta
from decimal import Decimal
from uuid import uuid4
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from orders.models import Order
from orders.services import checkout_web
from products.models import Category, Product
from .models import Network, Store, StoreMembership, StoreProduct


class DashboardTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        users = get_user_model().objects
        cls.owner = users.create_user("owner")
        cls.other = users.create_user("other")
        cls.cashier = users.create_user("cashier")
        cls.manager = users.create_user("manager")
        net = Network.objects.create(name="Rede A",owner=cls.owner)
        cls.a = Store.objects.create(network=net,name="A",slug="a",public=True)
        cls.b = Store.objects.create(network=net,name="B",slug="b",public=True)
        cls.c = Store.objects.create(network=Network.objects.create(name="Rede C",owner=cls.other),name="C",slug="c",public=True)
        StoreMembership.objects.create(store=cls.a,user=cls.cashier,role="cashier")
        StoreMembership.objects.create(store=cls.a,user=cls.manager,role="manager")
        cat = Category.objects.create(name="Mercearia")
        rice = Product.objects.create(category=cat,name="Arroz",price=10)
        beans = Product.objects.create(category=cat,name="Feijão",price=10)
        a = StoreProduct.objects.create(store=cls.a,product=rice,price=10,stock=10)
        StoreProduct.objects.create(store=cls.a,product=beans,price=5,stock=4)
        b = StoreProduct.objects.create(store=cls.b,product=rice,price=20,stock=10)
        c = StoreProduct.objects.create(store=cls.c,product=rice,price=99,stock=10)
        checkout_web(store_id=cls.a.pk,request_id=uuid4(),basket={a.pk:1})
        older = checkout_web(store_id=cls.a.pk,request_id=uuid4(),basket={a.pk:1})
        Order.objects.filter(pk=older.pk).update(created_at=timezone.now()-timedelta(days=20))
        checkout_web(store_id=cls.b.pk,request_id=uuid4(),basket={b.pk:2})
        checkout_web(store_id=cls.c.pk,request_id=uuid4(),basket={c.pk:1})

    def test_owner_aggregation_excludes_other_network_and_old_orders(self):
        self.client.force_login(self.owner)
        response=self.client.get("/gestao/")
        self.assertEqual(response.context["total_revenue"],Decimal("50"))
        self.assertEqual(response.context["total_orders"],2)
        self.assertEqual(response.context["total_units"],20)
        self.assertNotContains(response,"Rede C")

    def test_period_all_includes_old_order(self):
        self.client.force_login(self.owner)
        response=self.client.get("/gestao/?period=all")
        self.assertEqual(response.context["total_revenue"],Decimal("60"))
        self.assertEqual(response.context["total_orders"],3)

    def test_manager_only_assigned_store(self):
        self.client.force_login(self.manager)
        response=self.client.get("/gestao/?period=all")
        self.assertEqual(response.context["total_revenue"],Decimal("20"))
        self.assertEqual(len(response.context["rows"]),1)

    def test_cashier_sees_no_financial_metrics(self):
        self.client.force_login(self.cashier)
        response=self.client.get("/gestao/")
        self.assertFalse(response.context["has_managed_stores"])
        self.assertNotContains(response,"Vendas demonstrativas")
        self.assertNotContains(response,"R$ 10")
