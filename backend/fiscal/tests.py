from datetime import date, datetime, timezone as utc
from decimal import Decimal
from unittest.mock import patch
from uuid import uuid4

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import Client, TestCase
from orders.services import checkout_web
from products.models import Category, Product
from stores.models import Network, Store, StoreProduct, StoreMembership
from .models import FiscalEstablishment, FiscalRegimeVersion, OfferTaxVersion, TaxReference, OrderFiscalContext, LineFiscalContext
from .services import append_version, simulate
from .validators import normalize_cnpj, validate_cnpj

DAY = date(2027,1,1)


class ValidatorTests(TestCase):
    def test_numeric_and_alphanumeric_cnpj(self):
        for value in ("11.222.333/0001-81","12.ABC.345/01DE-35"):
            validate_cnpj(normalize_cnpj(value))
        self.assertEqual(normalize_cnpj("12.abc.345/01de-35"),"12ABC34501DE35")

    def test_invalid_digits_and_format(self):
        for value in ("12ABC34501DE36","00000000000000","12ABC34501DEX5","12ABC34501DÉ35","11 222333000181"):
            with self.assertRaises(ValidationError):
                validate_cnpj(value)


class FiscalTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        users = get_user_model().objects
        cls.owner = users.create_user("owner")
        cls.other = users.create_user("other")
        cls.manager = users.create_user("manager")
        cls.store = Store.objects.create(network=Network.objects.create(name="A",owner=cls.owner),name="A",slug="a",public=True)
        cls.outside = Store.objects.create(network=Network.objects.create(name="B",owner=cls.other),name="B",slug="b",public=True)
        StoreMembership.objects.create(store=cls.store,user=cls.manager,role="manager")
        product=Product.objects.create(category=Category.objects.create(name="Mercadoria"),name="Demo",price=10)
        cls.offer=StoreProduct.objects.create(store=cls.store,product=product,price=10,stock=20)
        cls.foreign=StoreProduct.objects.create(store=cls.outside,product=product,price=10,stock=20)
        cls.identity=FiscalEstablishment.objects.create(store=cls.store,cnpj="12ABC34501DE35",
            legal_name="Empresa fictícia",uf="SP",municipality_code="3550308",timezone_name="America/Sao_Paulo")
        cls.regime=FiscalRegimeVersion.objects.create(establishment=cls.identity,valid_from=DAY,
            regime="real",review_note="Cenário de teste, não classificação oficial",reviewed=True,created_by=cls.owner)
        # Códigos ilustrativos exclusivamente para testar formato e lógica.
        cls.rule=OfferTaxVersion.objects.create(offer=cls.offer,valid_from=DAY,ncm="12345678",
            cst="000",cclass="000001",treatment="standard",source="Cenário de teste",reviewed=True,created_by=cls.owner)

    def simulate(self, day=DAY, base=Decimal("100.00")):
        return simulate(store=self.store,offer=self.offer,day=day,base=base)

    def test_reference_seed_and_standard(self):
        self.assertEqual(TaxReference.objects.count(),1)
        result=self.simulate()
        self.assertEqual((result["cbs"],result["ibs_state"],result["ibs_city"],result["total"]),
                         (Decimal("10.40"),Decimal("0.05"),Decimal("0.05"),Decimal("10.50")))

    def test_reduced_and_zero(self):
        OfferTaxVersion.objects.filter(pk=self.rule.pk).update(treatment="reduced")
        self.assertEqual(self.simulate()["total"],Decimal("4.20"))
        OfferTaxVersion.objects.filter(pk=self.rule.pk).update(treatment="zero")
        self.assertEqual(self.simulate()["total"],Decimal("0.00"))

    def test_date_outside_reference_not_guessed(self):
        for day in (date(2026,12,31),date(2028,1,1)):
            with self.assertRaises(ValidationError):
                self.simulate(day)

    def test_unreviewed_or_special_or_simples_refused(self):
        FiscalRegimeVersion.objects.filter(pk=self.regime.pk).update(regime="simples")
        with self.assertRaises(ValidationError):
            self.simulate()
        FiscalRegimeVersion.objects.filter(pk=self.regime.pk).update(regime="real",special_treatment=True)
        with self.assertRaises(ValidationError):
            self.simulate()
        FiscalRegimeVersion.objects.filter(pk=self.regime.pk).update(special_treatment=False)
        OfferTaxVersion.objects.filter(pk=self.rule.pk).update(reviewed=False)
        with self.assertRaises(ValidationError):
            self.simulate()

    def test_rr_requires_manual_review_even_if_checkbox_false(self):
        FiscalEstablishment.objects.filter(pk=self.identity.pk).update(uf="RR")
        with self.assertRaisesMessage(ValidationError,"regional"):
            self.simulate()

    def test_foreign_offer_and_invalid_base_rejected(self):
        with self.assertRaises(ValidationError):
            simulate(store=self.store,offer=self.foreign,day=DAY,base=Decimal("100"))
        for base in (Decimal("-1"),Decimal("NaN"),Decimal("Infinity"),Decimal("1000000000000")):
            with self.assertRaises(ValidationError):
                self.simulate(base=base)

    def test_append_only_and_effective_date(self):
        newer=OfferTaxVersion(offer=self.offer,valid_from=date(2027,7,1),
            ncm="12345678",cst="000",cclass="000001",treatment="reduced",source="Exemplo",
            reviewed=True,created_by=self.owner)
        append_version(newer,self.store.pk,self.offer.tax_versions.all())
        self.assertEqual(self.simulate(date(2027,6,30))["total"],Decimal("10.50"))
        self.assertEqual(self.simulate(date(2027,7,1))["total"],Decimal("4.20"))
        with self.assertRaises(ValidationError):
            append_version(OfferTaxVersion(offer=self.offer,valid_from=DAY,ncm="12345678",
                source="teste",created_by=self.owner),self.store.pk,self.offer.tax_versions.all())

    def test_profile_and_rule_codes_validated(self):
        self.rule.cclass="200001"
        with self.assertRaises(ValidationError):
            self.rule.full_clean()

    def test_owner_ui_and_scope(self):
        self.client.force_login(self.owner)
        self.assertContains(self.client.get("/gestao/fiscal/loja/a/"),"Empresa fictícia")
        self.assertEqual(self.client.get("/gestao/fiscal/loja/b/").status_code,404)
        self.assertEqual(self.client.get(f"/gestao/fiscal/loja/a/produto/{self.foreign.pk}/simular/").status_code,404)
        self.client.force_login(self.manager)
        self.assertEqual(self.client.get("/gestao/fiscal/loja/a/").status_code,404)

    def test_identity_form_accepts_mask_and_scope(self):
        self.client.force_login(self.owner)
        response=self.client.post("/gestao/fiscal/loja/a/identidade/", {
            "cnpj":"12.ABC.345/01DE-35","legal_name":"Nova razão fictícia","state_registration":"",
            "uf":"SP","municipality_code":"3550308","timezone_name":"America/Sao_Paulo","store":self.outside.pk})
        self.assertEqual(response.status_code,302)
        self.identity.refresh_from_db()
        self.assertEqual(self.identity.cnpj,"12ABC34501DE35")
        self.assertEqual(self.identity.store_id,self.store.pk)

    def test_simulation_ui_requires_csrf(self):
        strict=Client(enforce_csrf_checks=True)
        strict.force_login(self.owner)
        self.assertEqual(strict.post(f"/gestao/fiscal/loja/a/produto/{self.offer.pk}/simular/",
            {"base":"100","day":"2027-01-01"}).status_code,403)
        self.client.force_login(self.owner)
        self.assertContains(self.client.post(f"/gestao/fiscal/loja/a/produto/{self.offer.pk}/simular/",
            {"base":"100","day":"2027-01-01"}),"10.50")

    def test_sale_snapshot_preserves_rule_and_no_tax_in_order(self):
        with patch("django.utils.timezone.now",return_value=datetime(2027,1,1,12,tzinfo=utc.utc)):
            token=uuid4()
            order=checkout_web(store_id=self.store.pk,request_id=token,basket={self.offer.pk:2})
            repeat=checkout_web(store_id=self.store.pk,request_id=token,basket={self.offer.pk:2})
        self.assertEqual(order.pk,repeat.pk)
        self.assertEqual(order.total,Decimal("20"))
        self.assertEqual(order.fiscal_context.local_date,DAY)
        self.assertEqual(order.fiscal_context.payload["reference"]["cbs"],"10.4000")
        cls=order.lines.get().fiscal_context.payload["classification"]
        self.assertEqual(cls["treatment"],"standard")
        self.assertNotIn("tax_total",order.fiscal_context.payload)
        OfferTaxVersion.objects.filter(pk=self.rule.pk).update(treatment="zero")
        self.assertEqual(order.lines.get().fiscal_context.payload["classification"]["treatment"],"standard")
        self.assertEqual(OrderFiscalContext.objects.count(),1)
        self.assertEqual(LineFiscalContext.objects.count(),1)
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(f"/gestao/fiscal/loja/b/pedido/{order.pk}/").status_code,404)

    def test_sale_at_local_midnight_keeps_previous_year(self):
        with patch("django.utils.timezone.now",return_value=datetime(2027,1,1,2,tzinfo=utc.utc)):
            order=checkout_web(store_id=self.store.pk,request_id=uuid4(),basket={self.offer.pk:1})
        self.assertEqual(order.fiscal_context.local_date,date(2026,12,31))
        self.assertIsNone(order.fiscal_context.payload["reference"])

    def test_existing_checkout_without_fiscal_setup_still_works(self):
        order=checkout_web(store_id=self.outside.pk,request_id=uuid4(),basket={self.foreign.pk:1})
        self.assertEqual(order.total,Decimal("10"))
        self.assertIsNone(order.fiscal_context.local_date)
        self.assertIsNone(order.fiscal_context.payload["identity"])

    def test_inventory_snapshot_keeps_current_stock_and_classification(self):
        from .services import capture_inventory
        from stores.services import record_movement
        with patch("django.utils.timezone.now",return_value=datetime(2027,1,1,12,tzinfo=utc.utc)):
            StoreProduct.objects.filter(pk=self.offer.pk).update(active=False)
            snapshot=capture_inventory(store_id=self.store.pk,actor=self.owner)
        line=snapshot.lines.get()
        self.assertEqual(snapshot.local_date,DAY)
        self.assertEqual(snapshot.cnpj,self.identity.cnpj)
        self.assertEqual((line.quantity,line.ncm,line.active),(20,"12345678",False))
        record_movement(store_id=self.store.pk,offer_id=self.offer.pk,delta=-3,reason="Teste")
        OfferTaxVersion.objects.filter(pk=self.rule.pk).update(ncm="00000000")
        line.refresh_from_db()
        self.assertEqual((line.quantity,line.ncm),(20,"12345678"))
        self.assertEqual(snapshot.lines.count(),1)

    def test_inventory_export_scope_no_backdate_and_csv_safety(self):
        import csv
        import io
        from .models import FiscalInventorySnapshot
        Product.objects.filter(pk=self.offer.product_id).update(name="=1+1")
        self.client.force_login(self.owner)
        route="/gestao/fiscal/loja/a/inventario/"
        with patch("django.utils.timezone.now",return_value=datetime(2026,12,21,12,tzinfo=utc.utc)):
            self.assertEqual(self.client.post(route,{"day":"2027-01-01","store":self.outside.pk}).status_code,302)
        snap=FiscalInventorySnapshot.objects.get()
        self.assertEqual(snap.local_date,date(2026,12,21))
        self.assertEqual(snap.store_id,self.store.pk)
        url=route+f"{snap.pk}.csv"
        response=self.client.get(url)
        self.assertEqual(response.status_code,200)
        self.assertTrue({"private", "no-store"}.issubset({part.strip() for part in response["Cache-Control"].split(",")}))
        row=list(csv.DictReader(io.StringIO(response.content.decode())))[0]
        self.assertEqual(row["produto"],"'=1+1")
        self.assertEqual(row["custo_unitario"],"")
        self.assertEqual(row["documento_entrada"],"")
        self.assertEqual(row["status"],"PENDENTE_CONFERENCIA")
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(url).status_code,404)
        self.assertEqual(self.client.get(f"/gestao/fiscal/loja/b/inventario/{snap.pk}.csv").status_code,404)
        self.client.force_login(self.manager)
        self.assertEqual(self.client.post(route).status_code,404)
        self.assertEqual(FiscalInventorySnapshot.objects.count(),1)

    def test_inventory_capture_requires_csrf(self):
        from .models import FiscalInventorySnapshot
        strict=Client(enforce_csrf_checks=True)
        strict.force_login(self.owner)
        self.assertEqual(strict.post("/gestao/fiscal/loja/a/inventario/").status_code,403)
        self.assertEqual(FiscalInventorySnapshot.objects.count(),0)
