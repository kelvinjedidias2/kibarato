from datetime import date
from decimal import Decimal
from django.db import migrations


def seed_reference(apps, schema_editor):
    Reference = apps.get_model("fiscal", "TaxReference")
    Reference.objects.using(schema_editor.connection.alias).get_or_create(
        code="BR-RTC-2027-2026-12-16",
        defaults={"valid_from":date(2027,1,1),"valid_until":date(2027,12,31),
                  "cbs":Decimal("10.4"),"ibs_state":Decimal("0.05"),"ibs_city":Decimal("0.05"),
                  "source":"https://www.gov.br/fazenda/pt-br/assuntos/noticias/2026/dezembro/cartilha-da-receita-federal-tira-duvidas-sobre-a-cbs-e-desmonta-boatos-sobre-a-reforma-tributaria/"})


class Migration(migrations.Migration):
    dependencies = [("fiscal", "0001_initial")]
    operations = [migrations.RunPython(seed_reference, migrations.RunPython.noop)]
