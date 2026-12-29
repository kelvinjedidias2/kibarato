"""Optional actual Chromium UI acceptance; run only on an isolated Django test DB.

From repo root: PYTHONPATH=.:backend python backend/manage.py test qa.web_smoke
(install playwright and Chromium; CHROMIUM_EXECUTABLE can select a system browser).
"""
import os
from concurrent.futures import ThreadPoolExecutor
from django.db import connections
from pathlib import Path
from decimal import Decimal
from io import StringIO
from django.core.management import call_command
from django.test import LiveServerTestCase, override_settings
from orders.models import Order
from stores.models import StoreProduct
from pos.models import CashSession
from fiscal.models import FiscalInventorySnapshot
from playwright.sync_api import sync_playwright, expect


class BrowserAcceptance(LiveServerTestCase):
    @override_settings(DEBUG=True)
    def test_browser_journey(self):
        out = StringIO()
        call_command("seed_demo", confirm_demo=True, stdout=out)
        passwords = dict(line.split(": ", 1) for line in out.getvalue().splitlines()
                         if line.startswith("demo_"))
        offer = StoreProduct.objects.get(store__slug="demo-centro", product__name="Arroz 5 kg")
        initial = offer.stock
        save = Path(os.environ.get("QA_SCREENSHOTS", "/tmp/kibarato-qa"))
        save.mkdir(parents=True, exist_ok=True)
        with sync_playwright() as p:
            browser = p.chromium.launch(executable_path=os.environ.get("CHROMIUM_EXECUTABLE") or None,
                                         args=["--no-sandbox"])
            context = browser.new_context(viewport={"width": 1280, "height": 800})
            page = context.new_page()
            page.set_default_timeout(8000)
            errors = []
            page.on("pageerror", lambda exc: errors.append(str(exc)))
            # Playwright sync owns an asyncio loop in this thread. Django ORM
            # reads must run on a separate synchronous connection; do not turn
            # off Django's async-safety guard.
            def db_read(fn):
                def work():
                    try:
                        return fn()
                    finally:
                        connections.close_all()
                with ThreadPoolExecutor(max_workers=1) as pool:
                    return pool.submit(work).result()
            def go(path):
                result = page.goto(self.live_server_url + path)
                self.assertEqual(result.status, 200, path)
            def snapshot(name):
                page.screenshot(path=str(save / (name + ".png")), full_page=True)
                self.assertTrue(page.locator("h1").first.is_visible(), name)
            def login(username):
                go("/accounts/login/?next=/gestao/")
                page.locator("#id_username").fill(username)
                page.locator("#id_password").fill(passwords[username])
                page.get_by_role("button", name="Entrar").click()
                go("/gestao/")
            def logout():
                page.get_by_role("button", name="Sair").click()
            go("/")
            snapshot("01-home")
            page.get_by_role("link", name="Mercado Horizonte (demo) — Centro").click()
            snapshot("02-catalogo")
            page.locator("li").filter(has_text="Arroz 5 kg").get_by_role("button", name="Adicionar ao carrinho").click()
            if "carrinho" not in page.url:
                page.get_by_role("link", name="Ver carrinho").click()
            snapshot("03-carrinho")
            page.get_by_role("button", name="Finalizar pedido demonstrativo").click()
            expect(page.get_by_role("heading", name="Pedido demonstrativo registrado")).to_be_visible()
            snapshot("04-pedido")
            db_read(offer.refresh_from_db)
            self.assertEqual(offer.stock, initial - 1)
            login("demo_caixa")
            expect(page.get_by_text("Operador de caixa — acesso de gestão restrito.")).to_be_visible()
            expect(page.get_by_text("Vendas demonstrativas", exact=True)).to_have_count(0)
            page.get_by_role("link", name="Abrir PDV").click()
            page.locator("#id_opening_cash").fill("50.00")
            page.get_by_role("button", name="Abrir meu caixa").click()
            # Opening a cash session redirects directly to the sale form.
            expect(page.locator("#sale-form")).to_be_visible()
            page.locator('select[name="offer"]').select_option(str(offer.pk))
            page.locator('input[name="quantity"]').fill("2")
            page.locator("#id_method").select_option("cash")
            page.locator("#id_cash_received").fill("60.00")
            expect(page.locator("#id_expected_total")).to_have_value("51.80")
            expect(page.locator("#change")).to_contain_text("8,20")
            snapshot("05-pdv-venda")
            page.get_by_role("button", name="Confirmar venda demonstrativa").click()
            expect(page.get_by_role("heading", name="Recibo demonstrativo")).to_be_visible()
            snapshot("06-pdv-recibo")
            db_read(offer.refresh_from_db)
            self.assertEqual(offer.stock, initial - 3)
            self.assertEqual(db_read(lambda: Order.objects.filter(store_id=offer.store_id).count()), 2)
            go("/gestao/")
            logout()
            login("demo_dono")
            snapshot("07-painel")
            expect(page.get_by_text("Centro", exact=True)).to_be_visible()
            expect(page.get_by_text("Bairro", exact=True)).to_be_visible()
            go("/gestao/loja/demo-centro/estoque/")
            snapshot("08-estoque")
            go("/gestao/loja/demo-centro/pedidos/")
            snapshot("09-pedidos")
            go("/gestao/loja/demo-centro/funcionarios/")
            snapshot("10-funcionarios")
            go("/gestao/fiscal/loja/demo-centro/")
            snapshot("11-fiscal")
            page.get_by_role("link", name="Capturar e exportar saldos").click()
            page.get_by_role("button", name="Registrar saldo atual").click()
            self.assertEqual(db_read(lambda: FiscalInventorySnapshot.objects.filter(store_id=offer.store_id).count()), 1)
            link = page.get_by_role("link", name="Exportar CSV").get_attribute("href")
            csv = context.request.get(self.live_server_url + link)
            self.assertEqual(csv.status, 200)
            self.assertIn("Arroz", csv.text())
            snapshot("12-inventario-fiscal")
            go("/gestao/")
            page.set_viewport_size({"width": 390, "height": 844})
            snapshot("13-painel-mobile")
            self.assertLessEqual(page.evaluate("document.documentElement.scrollWidth"), 390)
            logout()
            login("demo_gerente")
            self.assertEqual(page.goto(self.live_server_url +
                             "/gestao/loja/demo-bairro/estoque/").status, 404)
            go("/gestao/")
            logout()
            login("demo_outra_rede")
            self.assertEqual(page.goto(self.live_server_url +
                             "/gestao/loja/demo-centro/estoque/").status, 404)
            go("/gestao/")
            logout()
            login("demo_caixa")
            go("/gestao/pdv/loja/demo-centro/")
            page.get_by_role("link", name="Encerrar caixa").click()
            page.locator("#id_counted_cash").fill("101.80")
            page.get_by_role("button", name="Confirmar fechamento").click()
            session = db_read(lambda: CashSession.objects.get(store_id=offer.store_id))
            self.assertIsNotNone(session.closed_at)
            self.assertEqual(session.expected_cash, Decimal("101.80"))
            self.assertEqual(session.difference, Decimal("0.00"))
            snapshot("14-fechamento")
            self.assertEqual(errors, [])
            context.close()
            browser.close()
            print("CHROMIUM OK: 14 telas, web + PDV + estoque + fiscal + isolamento + mobile.")
