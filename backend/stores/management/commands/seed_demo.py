"""Dados totalmente fictícios; execute apenas num banco descartável."""
import secrets
from decimal import Decimal
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from products.models import Category, Product
from stores.models import InventoryMovement, Network, Store, StoreMembership, StoreProduct
from stores.services import record_movement


class Command(BaseCommand):
    help = "Prepara uma demonstração em banco vazio de desenvolvimento, sem dados pessoais."

    def add_arguments(self, parser):
        parser.add_argument("--confirm-demo", action="store_true",
                            help="Confirma que o banco é descartável e só para demonstração.")

    def handle(self, *args, **options):
        if not options["confirm_demo"] or not settings.DEBUG:
            raise CommandError("Use somente em desenvolvimento: --confirm-demo e DEBUG=True.")
        users = get_user_model().objects
        # Não tocar em cadastros reais, nem alterar senhas de contas existentes.
        if Network.objects.exists() or Product.objects.exists() or users.filter(is_superuser=False).exists():
            raise CommandError("O banco já possui dados. Utilize uma base descartável vazia.")
        credentials = {}
        with transaction.atomic():
            def make_user(username):
                password = secrets.token_urlsafe(18)
                user = users.create_user(username, password=password)
                credentials[username] = password
                return user

            owner = make_user("demo_dono")
            manager = make_user("demo_gerente")
            cashier = make_user("demo_caixa")
            other = make_user("demo_outra_rede")
            network = Network.objects.create(name="Mercado Horizonte (demo)", owner=owner)
            a = Store.objects.create(network=network,name="Centro",slug="demo-centro",public=True)
            b = Store.objects.create(network=network,name="Bairro",slug="demo-bairro",public=True)
            c = Store.objects.create(network=Network.objects.create(name="Outra rede (demo)",owner=other),
                                     name="Filial externa",slug="demo-externa",public=False)
            StoreMembership.objects.create(store=a,user=manager,role="manager")
            StoreMembership.objects.create(store=a,user=cashier,role="cashier")
            category = Category.objects.create(name="Mercearia (demo)")
            for name, price, quantity in [("Arroz 5 kg", "25.90", 32),("Feijão 1 kg", "8.50", 45),
                                          ("Macarrão 500 g", "4.90", 60)]:
                product = Product.objects.create(name=name, category=category, price=Decimal(price))
                for store,mult,stock in [(a,Decimal("1.00"),quantity),
                                         (b,Decimal("1.10"),quantity//2),(c,Decimal("1.20"),5)]:
                    offer = StoreProduct.objects.create(store=store,product=product,
                        price=(Decimal(price)*mult).quantize(Decimal("0.01")))
                    record_movement(store_id=store.pk,offer_id=offer.pk,delta=stock,
                                    reason="Estoque inicial fictício",kind=InventoryMovement.Kind.OPENING)
        self.stdout.write(self.style.SUCCESS("Demo criada. Senhas aleatórias abaixo; use apenas localmente."))
        for username,password in credentials.items():
            self.stdout.write(f"{username}: {password}")
