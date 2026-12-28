from io import StringIO

from django.contrib.auth import get_user_model
from django.contrib.sessions.models import Session
from django.core.exceptions import ImproperlyConfigured
from django.core.management import call_command, CommandError
from django.test import TestCase, override_settings
from django.urls import reverse

from config.security import validate_production
from sync.models import SyncDevice
from sync.tests import setup
from sync.services import submit
from datetime import datetime, timezone
from uuid import uuid4


class SecurityTests(TestCase):
    def test_production_settings_fail_closed(self):
        secret="aB8!Q7_z" * 10
        validate_production(secret,["shop.example.com"],"random-password-long","verify-full")
        for args in [
            ("REPLACE_WITH_RANDOM_DJANGO_KEY",["shop.example.com"],"random-password-long","verify-full"),
            (secret,["*"],"random-password-long","verify-full"),
            (secret,[".example.com"],"random-password-long","verify-full"),
            (secret,[],"random-password-long","verify-full"),
            (secret,["shop.example.com"],"REPLACE_WITH_RANDOM_PASSWORD","verify-full"),
            (secret,["shop.example.com"],"random-password-long","prefer"),
        ]:
            with self.subTest(args=args), self.assertRaises(ImproperlyConfigured):
                validate_production(*args)

    def test_private_response_is_not_cached_and_headers(self):
        user=get_user_model().objects.create_user("security-test")
        self.client.force_login(user)
        for path in ("/gestao/","/accounts/login/","/api/sync/v1/catalog/"):
            response=self.client.get(path)
            self.assertIn("no-store",response["Cache-Control"])
            self.assertIn("private",response["Cache-Control"])
            self.assertEqual(response["X-Content-Type-Options"],"nosniff")
            self.assertEqual(response["Referrer-Policy"],"same-origin")
            # X-Frame-Options is attached by clickjacking middleware.
            self.assertEqual(response["X-Frame-Options"],"DENY")

    @override_settings(DEBUG=False, SECURE_SSL_REDIRECT=False)
    def test_bearer_rejected_without_tls_in_production(self):
        *_,token=setup()
        path=reverse("sync-catalog")
        self.assertEqual(self.client.get(path,HTTP_AUTHORIZATION="Bearer "+token).status_code,401)
        self.assertEqual(self.client.get(path,secure=True,HTTP_AUTHORIZATION="Bearer "+token).status_code,200)

    def test_restored_credentials_invalidation_preserves_order(self):
        store,cashier,offer,foreign,session,device,token=setup()
        payload={"id":str(uuid4()),"session_id":session.pk,"created_at":datetime.now(timezone.utc).isoformat(),
                 "items":[{"offer_id":offer.pk,"quantity":1,"unit_cents":1230}],"method":"card","received_cents":None}
        order=submit(device,payload)
        self.client.force_login(cashier)
        self.assertTrue(Session.objects.exists())
        with self.assertRaises(CommandError):
            call_command("invalidate_restored_credentials")
        self.assertTrue(SyncDevice.objects.get(pk=device.pk).active)
        call_command("invalidate_restored_credentials","--confirm-recovery",stdout=StringIO())
        self.assertFalse(SyncDevice.objects.get(pk=device.pk).active)
        self.assertFalse(Session.objects.exists())
        self.assertTrue(order.offline_submission)
        self.assertEqual(self.client.get(reverse("sync-catalog"),secure=True,HTTP_AUTHORIZATION="Bearer "+token).status_code,401)
