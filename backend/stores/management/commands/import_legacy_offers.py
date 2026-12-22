from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from products.models import Product
from stores.models import Store, StoreProduct, InventoryMovement
from stores.services import record_movement


class Command(BaseCommand):
    help = "Prévia/importação do catálogo legado para UMA filial confirmada."

    def add_arguments(self, parser):
        parser.add_argument("--store", required=True, help="Slug da filial de origem do saldo antigo")
        parser.add_argument("--apply", action="store_true", help="Sem isto, somente uma prévia")

    @transaction.atomic
    def handle(self, *args, **options):
        try:
            query = Store.objects.select_for_update() if options["apply"] else Store.objects
            store = query.get(slug=options["store"])
        except Store.DoesNotExist as exc:
            raise CommandError("Filial inexistente.") from exc
        products = Product.objects.all()
        existing = StoreProduct.objects.filter(store=store).values_list("product_id", flat=True)
        pending = products.exclude(pk__in=existing)
        count = pending.count()
        if pending.filter(price__lt=0).exists():
            raise CommandError("Há preços negativos no legado. Corrija-os primeiro.")
        if not options["apply"]:
            self.stdout.write(f"Prévia: {count} ofertas novas em {store.slug}. Nenhuma escrita.")
            return
        created = 0
        for product in pending.iterator():
            offer, new = StoreProduct.objects.get_or_create(
                store=store, product=product,
                defaults={"price": product.price, "stock": 0, "active": product.active},
            )
            if new and product.stock:
                record_movement(store_id=store.pk, offer_id=offer.pk, delta=product.stock,
                                kind=InventoryMovement.Kind.OPENING, reason="Importação legada")
            created += int(new)
        self.stdout.write(self.style.SUCCESS(f"{created} ofertas criadas; existentes preservadas."))
