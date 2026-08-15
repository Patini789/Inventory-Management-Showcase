from datetime import date

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse

from .models import DetalleOrden, Material, Orden, PedidoMaterial, PrestamoMaterial, Producto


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


class InventorySecurityTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command('seed_demo', verbosity=0)
        user_model = get_user_model()
        cls.admin = user_model.objects.get(username='demo_jefe')
        cls.warehouse = user_model.objects.get(username='demo_almacen')
        cls.sales = user_model.objects.get(username='demo_ventas')

    def test_unauthenticated_views_redirect_to_the_login_route(self):
        target = reverse('catalogo_productos')
        response = self.client.get(target)

        self.assertRedirects(response, f'{reverse("login")}?next={target}')

    def test_product_deactivation_requires_post(self):
        product = Producto.objects.get(sku='DEMO-001')
        self.client.force_login(self.admin)

        response = self.client.get(reverse('eliminar_producto', args=[product.pk]))
        product.refresh_from_db()

        self.assertEqual(response.status_code, 405)
        self.assertTrue(product.activo)

        response = self.client.post(reverse('eliminar_producto', args=[product.pk]))
        product.refresh_from_db()

        self.assertRedirects(response, reverse('catalogo_productos'))
        self.assertFalse(product.activo)

    def test_negative_sale_is_rejected_without_changing_stock(self):
        product = Producto.objects.get(sku='DEMO-001')
        orders_before = Orden.objects.count()
        stock_before = product.stock_exhibicion
        self.client.force_login(self.sales)

        response = self.client.post(
            reverse('crear_venta'),
            {
                'cliente': 'Cliente de Prueba',
                'tipo_venta': 'MENUDEO',
                'producto_id': product.pk,
                'cantidad': '-1',
                'tomar_exhibicion': 'on',
            },
        )
        product.refresh_from_db()

        self.assertRedirects(response, reverse('crear_venta'))
        self.assertEqual(product.stock_exhibicion, stock_before)
        self.assertEqual(Orden.objects.count(), orders_before)

    def test_invalid_production_quantity_is_rejected(self):
        product = Producto.objects.get(sku='DEMO-001')
        self.client.force_login(self.warehouse)

        response = self.client.post(
            reverse('producir_para_stock'),
            {'producto_id': product.pk, 'cantidad': 'not-a-number'},
        )

        self.assertRedirects(response, reverse('producir_para_stock'))

    def test_negative_material_movements_are_rejected(self):
        material = Material.objects.get(nombre='Madera de pino')
        stock_before = material.stock_actual
        loans_before = PrestamoMaterial.objects.count()
        purchases_before = PedidoMaterial.objects.count()
        self.client.force_login(self.warehouse)

        loan_response = self.client.post(
            reverse('prestar_material'),
            {
                'material_id': material.pk,
                'cantidad': '-1',
                'entregado_a': 'Prueba',
                'proyecto': 'Prueba',
            },
        )
        purchase_response = self.client.post(
            reverse('solicitar_material'),
            {
                'material': material.pk,
                'cantidad': '-1',
                'fecha_esperada': date.today().isoformat(),
            },
        )
        material.refresh_from_db()

        self.assertRedirects(loan_response, reverse('prestar_material'))
        self.assertEqual(purchase_response.status_code, 200)
        self.assertEqual(material.stock_actual, stock_before)
        self.assertEqual(PrestamoMaterial.objects.count(), loans_before)
        self.assertEqual(PedidoMaterial.objects.count(), purchases_before)

        self.client.force_login(self.admin)
        adjustment_response = self.client.post(
            reverse('actualizar_stock_material', args=[material.pk]),
            {'nuevo_stock': '-1'},
        )
        material.refresh_from_db()

        self.assertRedirects(adjustment_response, reverse('inventario_print'))
        self.assertEqual(material.stock_actual, stock_before)

    def test_pending_purchase_cannot_be_received(self):
        purchase = PedidoMaterial.objects.get(estatus='PENDIENTE', recibido=False)
        material = Material.objects.get(pk=purchase.material_id)
        stock_before = material.stock_actual
        self.client.force_login(self.warehouse)

        response = self.client.post(
            reverse('recibir_pedido_material', args=[purchase.pk]),
            {'notas_recepcion': 'No debe recibirse'},
        )
        purchase.refresh_from_db()
        material.refresh_from_db()

        self.assertRedirects(response, reverse('llegadas_material'))
        self.assertFalse(purchase.recibido)
        self.assertEqual(material.stock_actual, stock_before)

    def test_approved_purchase_updates_stock_once_when_received(self):
        purchase = PedidoMaterial.objects.get(estatus='APROBADO', recibido=False)
        material = Material.objects.get(pk=purchase.material_id)
        stock_before = material.stock_actual
        self.client.force_login(self.warehouse)

        response = self.client.post(
            reverse('recibir_pedido_material', args=[purchase.pk]),
            {'notas_recepcion': 'Recepcion de prueba'},
        )
        purchase.refresh_from_db()
        material.refresh_from_db()

        self.assertRedirects(response, reverse('llegadas_material'))
        self.assertTrue(purchase.recibido)
        self.assertEqual(material.stock_actual, stock_before + purchase.cantidad)

    def test_removed_product_state_route_is_not_available(self):
        self.client.force_login(self.warehouse)

        response = self.client.post('/inventario/producto/estado/1/', {'estado': 'TERMINADO'})

        self.assertEqual(response.status_code, 404)

    def test_database_constraint_rejects_negative_order_detail(self):
        product = Producto.objects.get(sku='DEMO-001')
        order = Orden.objects.create(
            vendedor=self.sales,
            cliente='Cliente de Restricciones',
            tipo_venta='MENUDEO',
            creado_por=self.sales,
            modificado_por=self.sales,
        )

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                DetalleOrden.objects.create(
                    orden=order,
                    producto=product,
                    cantidad=-1,
                    creado_por=self.sales,
                    modificado_por=self.sales,
                )
