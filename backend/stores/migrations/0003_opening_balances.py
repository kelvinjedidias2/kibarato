from django.db import migrations


def opening_balances(apps, schema_editor):
    Offer = apps.get_model("stores", "StoreProduct")
    Movement = apps.get_model("stores", "InventoryMovement")
    alias = schema_editor.connection.alias
    for offer in Offer.objects.using(alias).filter(stock__gt=0).iterator():
        Movement.objects.using(alias).create(
            offer_id=offer.pk, delta=offer.stock, balance_after=offer.stock,
            kind="opening", reason="Saldo existente na implantação do histórico",
        )


class Migration(migrations.Migration):
    dependencies = [("stores", "0002_inventorymovement")]
    operations = [migrations.RunPython(opening_balances, migrations.RunPython.noop)]
