from uuid import UUID
from django.core.management.base import BaseCommand, CommandError
from sync.models import SyncDevice


class Command(BaseCommand):
    help="Revoga dispositivo sem apagar vendas ou histórico."

    def add_arguments(self, parser):
        parser.add_argument("device_id", type=UUID)

    def handle(self,*args,**opts):
        if not SyncDevice.objects.filter(pk=opts["device_id"]).update(active=False):
            raise CommandError("Dispositivo não encontrado.")
        self.stdout.write("Dispositivo revogado.")
