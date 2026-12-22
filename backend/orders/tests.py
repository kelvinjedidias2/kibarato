from decimal import Decimal
from uuid import uuid4
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import Client, TestCase
from products.models import Category, Product
from stores.models import InventoryMovement, Network, Store, StoreProduct
from .models import Order
from .services import checkout_web


class CheckoutTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.owner = get_user_model().objects.create_user("owner")
        cls.other = get_user_model().objects.create_user("other")
        cls.a = Store.objects.create(network=Network.objects.create(name="A", owner=cls.owner), name="A",slug="a",public=True)
        cls.b = Store.objects.create(network=Network.objects.create(name="B", owner=cls.other), name="B",slug="b",public=True)
        cat = Category.objects.create(name="Comida")
        rice = Product.objects.create(category=cat,name="Arroz",price=999)
        beans = Product.objects.create(category=cat,name="Feijão",price=999)
        cls.offer = StoreProduct.objects.create(store=cls.a,product=rice,price="10.25",stock=5)
        cls.beans = StoreProduct.objects.create(store=cls.a,product=beans,price="6.10",stock=1)
        cls.foreign = StoreProduct.objects.create(store=cls.b,product=rice,price="12.00",stock=20)

    def test_checkout_uses_server_price_and_records_movement(self):
        order=checkout_web(store_id=self.a.pk,request_id=uuid4(),basket={self.offer.pk:2})
        self.offer.refresh_from_db()
        self.assertEqual(self.offer.stock,3)
        self.assertEqual(order.total,Decimal("20.50"))
        self.assertEqual(order.lines.get().unit_price,Decimal("10.25"))
        self.assertEqual(self.offer.movements.get().kind,InventoryMovement.Kind.SALE)

    def test_retry_same_uuid_does_not_debit_twice(self):
        token=uuid4()
        one=checkout_web(store_id=self.a.pk,request_id=token,basket={self.offer.pk:2})
        two=checkout_web(store_id=self.a.pk,request_id=token,basket={self.offer.pk:2})
        self.assertEqual(one.pk,two.pk)
        self.offer.refresh_from_db()
        self.assertEqual(self.offer.stock,3)
        self.assertEqual(Order.objects.count(),1)
        self.assertEqual(self.offer.movements.count(),1)

    def test_multiline_insufficient_stock_rolls_back_all(self):
        with self.assertRaises(ValidationError):
            checkout_web(store_id=self.a.pk,request_id=uuid4(),basket={self.offer.pk:2,self.beans.pk:2})
        self.offer.refresh_from_db()
        self.beans.refresh_from_db()
        self.assertEqual((self.offer.stock,self.beans.stock),(5,1))
        self.assertFalse(Order.objects.exists())
        self.assertFalse(InventoryMovement.objects.exists())

    def test_cross_store_rejected(self):
        with self.assertRaises(ValidationError):
            checkout_web(store_id=self.a.pk,request_id=uuid4(),basket={self.foreign.pk:2})
        self.assertFalse(Order.objects.exists())

    def test_hidden_store_rejected(self):
        self.a.public=False
        self.a.save()
        with self.assertRaises(ValidationError):
            checkout_web(store_id=self.a.pk,request_id=uuid4(),basket={self.offer.pk:1})

    def test_invalid_quantity(self):
        for quantity in (-1,0,1000,True):
            with self.assertRaises(ValidationError):
                checkout_web(store_id=self.a.pk,request_id=uuid4(),basket={self.offer.pk:quantity})

    def test_cart_and_checkout_flow_with_retry(self):
        self.assertEqual(self.client.post(f"/loja/a/carrinho/{self.offer.pk}/",{"quantity":"2","price":"0.01"}).status_code,302)
        response=self.client.get("/loja/a/carrinho/")
        self.assertContains(response,"20.50")
        token=response.context["token"]
        self.assertEqual(self.client.post("/loja/a/finalizar/",{"token":token}).status_code,302)
        self.assertContains(self.client.get("/loja/a/recibo/"),"20.50")
        self.assertEqual(self.client.post("/loja/a/finalizar/",{"token":token}).status_code,302)
        self.assertEqual(Order.objects.count(),1)
        self.assertEqual(self.client.get("/loja/b/recibo/").status_code,302)

    def test_separate_carts(self):
        self.client.post(f"/loja/a/carrinho/{self.offer.pk}/",{"quantity":"1"})
        self.client.post(f"/loja/b/carrinho/{self.foreign.pk}/",{"quantity":"2"})
        self.assertEqual(self.client.get("/loja/a/carrinho/").context["total"],Decimal("10.25"))
        self.assertEqual(self.client.get("/loja/b/carrinho/").context["total"],Decimal("24.00"))
        self.assertEqual(self.client.post(f"/loja/a/carrinho/{self.foreign.pk}/",{"quantity":"1"}).status_code,404)

    def test_stale_token_cannot_finalize_changed_cart(self):
        url=f"/loja/a/carrinho/{self.offer.pk}/"
        self.client.post(url,{"quantity":"1"})
        old=self.client.get("/loja/a/carrinho/").context["token"]
        self.client.post(url,{"quantity":"2"})
        self.assertContains(self.client.post("/loja/a/finalizar/",{"token":old}),"Carrinho alterado")
        self.assertFalse(Order.objects.exists())

    def test_csrf_required(self):
        strict=Client(enforce_csrf_checks=True)
        self.assertEqual(strict.post(f"/loja/a/carrinho/{self.offer.pk}/",{"quantity":"1"}).status_code,403)

    def test_manager_orders_scoped(self):
        checkout_web(store_id=self.a.pk,request_id=uuid4(),basket={self.offer.pk:1})
        self.client.force_login(self.other)
        self.assertEqual(self.client.get("/gestao/loja/a/pedidos/").status_code,404)
        self.client.force_login(self.owner)
        self.assertContains(self.client.get("/gestao/loja/a/pedidos/"),"10.25")
