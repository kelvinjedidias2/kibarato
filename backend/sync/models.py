import uuid
from django.conf import settings
from django.db import models


class SyncDevice(models.Model):
    """Credencial revogável, vinculada a uma filial e a um operador."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    store = models.ForeignKey("stores.Store", on_delete=models.PROTECT)
    operator = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    label = models.CharField(max_length=100)
    token_digest = models.CharField(max_length=64, unique=True, editable=False)
    active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)


class OfflineSubmission(models.Model):
    """Registra a origem e o conteúdo aceito, sem alterar a data fiscal do pedido."""
    order = models.OneToOneField("orders.Order", on_delete=models.PROTECT, related_name="offline_submission")
    device = models.ForeignKey(SyncDevice, on_delete=models.PROTECT)
    payload_digest = models.CharField(max_length=64)
    client_created_at = models.DateTimeField()
    accepted_at = models.DateTimeField(auto_now_add=True)
