import secrets
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from stores.access import visible_stores
from sync.models import SyncDevice
from sync.services import digest


class Command(BaseCommand):
    help = "Cria credencial de dispositivo (administrador do servidor); segredo exibido uma vez."

    def add_arguments(self, parser):
        parser.add_argument("--store", required=True)
        parser.add_argument("--operator", required=True)
        parser.add_argument("--label", required=True)

    def handle(self, *args, **opts):
        user = get_user_model().objects.filter(username=opts["operator"],is_active=True).first()
        if user is None:
            raise CommandError("Operador inválido.")
        store = visible_stores(user).filter(slug=opts["store"],active=True).first()
        if not store or not 1 <= len(opts["label"]) <= 100:
            raise CommandError("Filial não autorizada ou rótulo inválido.")
        token=secrets.token_urlsafe(32)
        device=SyncDevice.objects.create(store=store,operator=user,label=opts["label"],token_digest=digest(token))
        self.stdout.write(f"Dispositivo: {device.pk}\nToken (não publique): {token}")
