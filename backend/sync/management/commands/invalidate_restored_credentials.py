"""Procedimento explícito de recuperação, não é executado automaticamente."""
from django.contrib.sessions.models import Session
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from sync.models import SyncDevice


class Command(BaseCommand):
    help="Revoga todos os dispositivos e sessões web após desastre; preserva pedidos e histórico."

    def add_arguments(self,parser):
        parser.add_argument("--confirm-recovery",action="store_true")

    @transaction.atomic
    def handle(self,*args,**opts):
        if not opts["confirm_recovery"]:
            raise CommandError("Requer --confirm-recovery no banco restaurado e isolado.")
        devices=SyncDevice.objects.filter(active=True).update(active=False)
        sessions,_=Session.objects.all().delete()
        self.stdout.write(f"Dispositivos revogados: {devices}; sessões removidas: {sessions}.")
