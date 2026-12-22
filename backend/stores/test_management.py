from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import TestCase, Client
from products.models import Category, Product
from .models import Network, Store, StoreMembership, StoreProduct, InventoryMovement
from .services import record_movement


class ManagementTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        users = get_user_model().objects
        cls.owner = users.create_user("owner")
        cls.manager = users.create_user("manager")
        cls.other = users.create_user("other")
        cls.cashier = users.create_user("cashier")
        cls.a = Store.objects.create(network=Network.objects.create(name="A", owner=cls.owner), name="A", slug="a")
        cls.b = Store.objects.create(network=Network.objects.create(name="B", owner=cls.other), name="B", slug="b")
        cls.member = StoreMembership.objects.create(store=cls.a, user=cls.manager, role="manager")
        StoreMembership.objects.create(store=cls.a, user=cls.cashier, role="cashier")
        cat = Category.objects.create(name="Comida")
        cls.product = Product.objects.create(category=cat, name="Arroz", price=10)
        cls.other_product = Product.objects.create(category=cat, name="Feijão", price=6)
        cls.offer = StoreProduct.objects.create(store=cls.a, product=cls.product, price=10, stock=5)
        cls.foreign = StoreProduct.objects.create(store=cls.b, product=cls.product, price=11, stock=4)

    def test_owner_creates_employee_without_staff_privileges(self):
        self.client.force_login(self.owner)
        response = self.client.post("/gestao/loja/a/funcionarios/novo/", {
            "username": "newworker", "password1": "Local-Test-Password-984!", "password2": "Local-Test-Password-984!",
            "role": "cashier", "is_superuser": "1", "store": self.b.pk})
        self.assertEqual(response.status_code, 302)
        user = get_user_model().objects.get(username="newworker")
        self.assertFalse(user.is_staff)
        self.assertFalse(user.is_superuser)
        self.assertTrue(user.check_password("Local-Test-Password-984!"))
        self.assertTrue(StoreMembership.objects.filter(user=user, store=self.a, role="cashier").exists())

    def test_manager_cannot_manage_employees(self):
        self.client.force_login(self.manager)
        self.assertEqual(self.client.get("/gestao/loja/a/funcionarios/").status_code,404)

    def test_other_owner_cannot_edit_membership(self):
        self.client.force_login(self.other)
        self.assertEqual(self.client.post(f"/gestao/loja/b/funcionarios/{self.member.pk}/", {"role":"cashier"}).status_code,404)

    def test_deactivation_revokes_manager_access(self):
        self.client.force_login(self.owner)
        self.assertEqual(self.client.post(f"/gestao/loja/a/funcionarios/{self.member.pk}/", {"role":"manager"}).status_code,302)
        self.client.force_login(self.manager)
        self.assertEqual(self.client.get("/gestao/loja/a/estoque/").status_code,404)

    def test_create_offer_scoped_with_zero_initial_stock(self):
        self.client.force_login(self.manager)
        response = self.client.post("/gestao/loja/a/ofertas/nova/", {"product":self.other_product.pk,
            "price":"7.25", "active":"on", "stock":"999", "store":self.b.pk})
        self.assertEqual(response.status_code,302)
        offer = self.a.offers.get(product=self.other_product)
        self.assertEqual(offer.stock,0)
        self.assertFalse(self.b.offers.filter(product=self.other_product).exists())

    def test_edit_price_does_not_change_stock(self):
        self.client.force_login(self.manager)
        self.assertEqual(self.client.post(f"/gestao/loja/a/ofertas/{self.offer.pk}/editar/", {
            "price":"12.50","active":"on","stock":"1000"}).status_code,302)
        self.offer.refresh_from_db()
        self.assertEqual(self.offer.stock,5)
        self.assertEqual(str(self.offer.price),"12.50")

    def test_cannot_edit_other_store_offer_by_id(self):
        self.client.force_login(self.manager)
        self.assertEqual(self.client.post(f"/gestao/loja/a/ofertas/{self.foreign.pk}/editar/", {"price":"1"}).status_code,404)

    def test_adjustment_records_actor_and_balance(self):
        self.client.force_login(self.manager)
        response=self.client.post(f"/gestao/loja/a/ofertas/{self.offer.pk}/movimentar/", {"delta":"-2","reason":"Avaria"})
        self.assertEqual(response.status_code,302)
        self.offer.refresh_from_db()
        self.assertEqual(self.offer.stock,3)
        move=InventoryMovement.objects.get(offer=self.offer)
        self.assertEqual((move.delta,move.balance_after,move.actor),(-2,3,self.manager))

    def test_refuse_negative_stock(self):
        with self.assertRaises(ValidationError):
            record_movement(store_id=self.a.pk,offer_id=self.offer.pk,delta=-6,reason="Venda")
        self.offer.refresh_from_db()
        self.assertEqual(self.offer.stock,5)
        self.assertFalse(self.offer.movements.exists())

    def test_refuse_cross_store_service(self):
        with self.assertRaises(StoreProduct.DoesNotExist):
            record_movement(store_id=self.a.pk,offer_id=self.foreign.pk,delta=3,reason="Entrada")

    def test_cashier_cannot_adjust_inventory(self):
        self.client.force_login(self.cashier)
        self.assertEqual(self.client.post(f"/gestao/loja/a/ofertas/{self.offer.pk}/movimentar/", {"delta":"8","reason":"teste"}).status_code,404)

    def test_post_requires_csrf(self):
        strict = Client(enforce_csrf_checks=True)
        strict.force_login(self.owner)
        self.assertEqual(strict.post(f"/gestao/loja/a/ofertas/{self.offer.pk}/movimentar/", {"delta":"1","reason":"test"}).status_code,403)
