from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase

from .models import Material, Orden, Producto


class DemoSeedCommandTests(TestCase):
    def test_seed_demo_creates_a_synthetic_dataset(self):
        call_command('seed_demo')

        self.assertEqual(get_user_model().objects.count(), 3)
        self.assertEqual(Material.objects.count(), 4)
        self.assertEqual(Producto.objects.count(), 2)
        self.assertEqual(Orden.objects.count(), 4)
        self.assertEqual(
            set(get_user_model().objects.values_list('username', flat=True)),
            {'demo_jefe', 'demo_almacen', 'demo_ventas'},
        )
