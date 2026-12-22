from io import StringIO
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase, override_settings
from .models import Network, StoreProduct, InventoryMovement


@override_settings(DEBUG=True)
class DemoSeedTests(TestCase):
    def test_seed_requires_confirmation_and_does_not_overwrite(self):
        with self.assertRaises(CommandError):
            call_command("seed_demo",stdout=StringIO())
        output=StringIO()
        call_command("seed_demo",confirm_demo=True,stdout=output)
        self.assertEqual(Network.objects.count(),2)
        self.assertEqual(StoreProduct.objects.count(),9)
        self.assertEqual(InventoryMovement.objects.count(),9)
        self.assertEqual(get_user_model().objects.filter(is_staff=False).count(),4)
        password=next(line.split(": ",1)[1] for line in output.getvalue().splitlines()
                      if line.startswith("demo_dono: "))
        self.assertTrue(get_user_model().objects.get(username="demo_dono").check_password(password))
        with self.assertRaises(CommandError):
            call_command("seed_demo",confirm_demo=True,stdout=StringIO())
        self.assertEqual(StoreProduct.objects.count(),9)

    @override_settings(DEBUG=False)
    def test_seed_refuses_production(self):
        with self.assertRaises(CommandError):
            call_command("seed_demo",confirm_demo=True,stdout=StringIO())
