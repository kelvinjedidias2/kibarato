from decimal import Decimal

from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.http import Http404
from django.test import TestCase

from products.models import Category, Product
from .access import managed_store, public_offers, visible_stores
from .models import Network, Store, StoreMembership, StoreProduct


class IsolationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        users = get_user_model().objects
        cls.owner = users.create_user("owner")
        cls.other = users.create_user("other")
        cls.manager = users.create_user("manager")
        cls.cashier = users.create_user("cashier")
        cls.network = Network.objects.create(name="Rede A", owner=cls.owner)
        other_network = Network.objects.create(name="Rede B", owner=cls.other)
        cls.a = Store.objects.create(network=cls.network, name="A", slug="a", public=True)
        cls.b = Store.objects.create(network=cls.network, name="B", slug="b", public=True)
        cls.c = Store.objects.create(network=other_network, name="C", slug="c", public=True)
        StoreMembership.objects.create(store=cls.a, user=cls.manager, role="manager")
        StoreMembership.objects.create(store=cls.a, user=cls.cashier, role="cashier")
        StoreMembership.objects.create(store=cls.b, user=cls.manager, role="manager", active=False)
        category = Category.objects.create(name="Mercearia")
        cls.product = Product.objects.create(category=category, name="Arroz", price=99, stock=999)
        cls.offer_a = StoreProduct.objects.create(store=cls.a, product=cls.product, price=10, stock=3)
        cls.offer_b = StoreProduct.objects.create(store=cls.b, product=cls.product, price=12, stock=7)

    def test_owner_only_sees_own_network(self):
        self.assertCountEqual(visible_stores(self.owner), [self.a, self.b])
        with self.assertRaises(Http404):
            managed_store(self.owner, self.c.slug)

    def test_manager_not_authorized_elsewhere(self):
        self.assertEqual(list(visible_stores(self.manager)), [self.a])
        self.assertEqual(managed_store(self.manager, self.a.slug), self.a)
        for store in [self.b, self.c]:
            with self.assertRaises(Http404):
                managed_store(self.manager, store.slug)

    def test_cashier_cannot_manage(self):
        self.assertEqual(list(visible_stores(self.cashier)), [self.a])
        with self.assertRaises(Http404):
            managed_store(self.cashier, self.a.slug)

    def test_role_does_not_leak_from_another_membership(self):
        StoreMembership.objects.filter(store=self.a, user=self.manager).update(role="cashier")
        StoreMembership.objects.create(store=self.a, user=self.other, role="manager")
        with self.assertRaises(Http404):
            managed_store(self.manager, self.a.slug)

    def test_public_offers_scoped(self):
        self.assertEqual(list(public_offers(self.a)), [self.offer_a])
        self.assertEqual(self.offer_a.price, Decimal("10.00"))
        self.assertEqual(self.offer_b.stock, 7)

    def test_inactive_store_or_product_hidden(self):
        self.a.public = False
        self.a.save()
        self.assertFalse(public_offers(self.a).exists())
        self.b.active = False
        self.b.save()
        self.assertFalse(public_offers(self.b).exists())
        self.product.active = False
        self.product.save()
        self.assertFalse(public_offers(self.a).exists())

    def test_duplicate_offer_rejected(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            StoreProduct.objects.create(store=self.a, product=self.product, price=3)

    def test_negative_price_rejected(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            StoreProduct.objects.filter(pk=self.offer_a.pk).update(price=-1)

    def test_staff_without_platform_role_cannot_access_global_admin(self):
        from django.contrib.auth.models import Permission
        self.manager.is_staff = True
        self.manager.save()
        self.manager.user_permissions.add(Permission.objects.get(
            content_type__app_label="products", codename="view_product"))
        self.client.force_login(self.manager)
        self.assertEqual(self.client.get("/admin/products/product/").status_code, 403)

    def test_public_catalog_uses_only_store_offer(self):
        response = self.client.get("/loja/a/")
        self.assertContains(response, "10.00")
        self.assertNotContains(response, "12.00")
        self.assertNotContains(response, "estoque: 999")
        self.assertNotContains(response, "99.00")

    def test_public_search(self):
        self.assertContains(self.client.get("/loja/a/?q=arroz"), "Arroz")
        self.assertNotContains(self.client.get("/loja/a/?q=feijao"), "Arroz")

    def test_private_store_not_public(self):
        self.a.public = False
        self.a.save()
        self.assertEqual(self.client.get("/loja/a/").status_code, 404)

    def test_owner_creates_store_in_own_network(self):
        self.client.force_login(self.owner)
        response = self.client.post(f"/gestao/rede/{self.network.pk}/nova-loja/",
                                    {"name": "Filial 3", "slug": "filial-3", "network": self.c.network_id})
        self.assertRedirects(response, "/gestao/")
        self.assertEqual(Store.objects.get(slug="filial-3").network, self.network)

    def test_other_owner_cannot_create_store_by_guessing_id(self):
        self.client.force_login(self.other)
        response = self.client.post(f"/gestao/rede/{self.network.pk}/nova-loja/",
                                    {"name": "Invasora", "slug": "invasora"})
        self.assertEqual(response.status_code, 404)
        self.assertFalse(Store.objects.filter(slug="invasora").exists())

    def test_inventory_access(self):
        self.assertEqual(self.client.get("/gestao/loja/a/estoque/").status_code, 302)
        self.client.force_login(self.manager)
        self.assertEqual(self.client.get("/gestao/loja/a/estoque/").status_code, 200)
        self.assertEqual(self.client.get("/gestao/loja/b/estoque/").status_code, 404)
        self.client.force_login(self.cashier)
        self.assertEqual(self.client.get("/gestao/loja/a/estoque/").status_code, 404)

    def test_dashboard_does_not_show_other_network(self):
        self.client.force_login(self.owner)
        response = self.client.get("/gestao/")
        self.assertContains(response, "Rede A")
        self.assertNotContains(response, "Rede B")

    def test_legacy_import_is_explicit_and_idempotent(self):
        from io import StringIO
        from django.core.management import call_command
        new = Store.objects.create(network=self.network, name="Origem", slug="origem")
        call_command("import_legacy_offers", store=new.slug, stdout=StringIO())
        self.assertFalse(new.offers.exists())
        call_command("import_legacy_offers", store=new.slug, apply=True, stdout=StringIO())
        offer = new.offers.get(product=self.product)
        self.assertEqual(offer.stock, 999)
        offer.stock = 5
        offer.save()
        call_command("import_legacy_offers", store=new.slug, apply=True, stdout=StringIO())
        self.assertEqual(new.offers.get(product=self.product).stock, 5)
        self.assertFalse(self.c.offers.exists())

    def test_inactive_product_hidden_in_public_store(self):
        self.product.active = False
        self.product.save()
        self.assertFalse(public_offers(self.a).exists())
        self.assertFalse(public_offers(self.b).exists())
