import os
from datetime import date, timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from inventario.models import (
    DetalleOrden,
    Equipo,
    Iconos,
    Material,
    Orden,
    PedidoMaterial,
    PrestamoMaterial,
    Producto,
    Receta,
)


class Command(BaseCommand):
    help = 'Create the fictional dataset used by the public showcase.'

    def add_arguments(self, parser):
        parser.add_argument(
            '--reset',
            action='store_true',
            help='Delete existing local users and inventory records before seeding.',
        )
        parser.add_argument(
            '--password',
            default=os.environ.get('DEMO_PASSWORD', 'showcase-demo-123'),
            help='Password assigned to all demo users.',
        )

    def handle(self, *args, **options):
        user_model = get_user_model()
        domain_models = (
            PrestamoMaterial,
            PedidoMaterial,
            DetalleOrden,
            Orden,
            Receta,
            Producto,
            Material,
            Iconos,
            Equipo,
        )

        if not options['reset'] and (
            user_model.objects.exists()
            or any(model.objects.exists() for model in domain_models)
        ):
            raise CommandError(
                'The database is not empty. Re-run with --reset to replace it with demo data.'
            )

        with transaction.atomic():
            if options['reset']:
                for model in domain_models:
                    model.objects.all().delete()
                user_model.objects.all().delete()
                Group.objects.all().delete()

            users = self.create_users(options['password'])
            icons = self.create_icons(users['admin'])
            materials = self.create_materials(users['admin'])
            products = self.create_products(users['admin'], icons)
            self.create_recipes(users['admin'], materials, products)
            teams = self.create_teams(users)
            self.create_orders(users, products, teams)
            self.create_purchase_orders(users, materials)
            self.create_loan(users, materials['fasteners'])

        self.stdout.write(self.style.SUCCESS('Fictional showcase data created successfully.'))
        self.stdout.write('Demo users: demo_jefe, demo_almacen, demo_ventas')

    def create_users(self, password):
        user_model = get_user_model()
        users = {}
        user_specs = (
            ('admin', 'demo_jefe', 'Demo', 'Jefe', 'Jefe', True),
            ('warehouse', 'demo_almacen', 'Demo', 'Almacen', 'Almacen', False),
            ('sales', 'demo_ventas', 'Demo', 'Ventas', 'Vendedoras', False),
        )

        for key, username, first_name, last_name, group_name, is_superuser in user_specs:
            user = user_model.objects.create_user(
                username=username,
                password=password,
                first_name=first_name,
                last_name=last_name,
                is_staff=is_superuser,
                is_superuser=is_superuser,
            )
            group, _ = Group.objects.get_or_create(name=group_name)
            user.groups.add(group)
            users[key] = user

        return users

    def create_icons(self, admin):
        icon_specs = (
            ('Caja', 'bi-box'),
            ('Carrito', 'bi-cart'),
            ('Herramientas', 'bi-tools'),
            ('Camion', 'bi-truck'),
        )
        return {
            name: Iconos.objects.create(
                nombre=name,
                icono=icon,
                creado_por=admin,
                modificado_por=admin,
            )
            for name, icon in icon_specs
        }

    def create_materials(self, admin):
        material_specs = (
            ('Madera de pino', '120.00', Material.METROS, '80.00', '15.00'),
            ('Acero tubular', '210.00', Material.METROS, '50.00', '10.00'),
            ('Tornilleria', '1.50', Material.UNIDADES, '400.00', '100.00'),
            ('Pintura base', '85.00', Material.LITROS, '3.00', '5.00'),
        )
        materials = {}
        for name, cost, unit, stock, minimum in material_specs:
            materials[name] = Material.objects.create(
                nombre=name,
                precio_costo=Decimal(cost),
                unidad_medida=unit,
                stock_actual=Decimal(stock),
                stock_minimo=Decimal(minimum),
                creado_por=admin,
                modificado_por=admin,
            )
        return {
            'wood': materials['Madera de pino'],
            'steel': materials['Acero tubular'],
            'fasteners': materials['Tornilleria'],
            'paint': materials['Pintura base'],
        }

    def create_products(self, admin, icons):
        product_specs = (
            (
                'Carrito Aurora',
                'DEMO-001',
                '4800.00',
                '5600.00',
                '900.00',
                2,
                'Modulo de venta movil con acabado azul y superficie de acero.',
                icons['Carrito'],
            ),
            (
                'Carrito Brisa',
                'DEMO-002',
                '6200.00',
                '7200.00',
                '1100.00',
                1,
                'Modelo compacto para demostraciones y pedidos de temporada.',
                icons['Caja'],
            ),
        )
        products = {}
        for name, sku, wholesale, retail, labor, exhibition, description, icon in product_specs:
            products[name] = Producto.objects.create(
                nombre=name,
                sku=sku,
                precio_mayoreo=Decimal(wholesale),
                precio_menudeo=Decimal(retail),
                costo_mano_obra=Decimal(labor),
                stock_exhibicion=exhibition,
                descripcion=description,
                icono_representativo=icon,
                creado_por=admin,
                modificado_por=admin,
            )
        return {
            'aurora': products['Carrito Aurora'],
            'brisa': products['Carrito Brisa'],
        }

    def create_recipes(self, admin, materials, products):
        recipe_specs = (
            (products['aurora'], materials['wood'], '2.00'),
            (products['aurora'], materials['steel'], '1.00'),
            (products['aurora'], materials['fasteners'], '12.00'),
            (products['aurora'], materials['paint'], '0.50'),
            (products['brisa'], materials['wood'], '3.00'),
            (products['brisa'], materials['steel'], '1.50'),
            (products['brisa'], materials['fasteners'], '18.00'),
            (products['brisa'], materials['paint'], '0.75'),
        )
        for product, material, quantity in recipe_specs:
            Receta.objects.create(
                producto=product,
                material=material,
                cantidad_usada=Decimal(quantity),
                creado_por=admin,
                modificado_por=admin,
            )

    def create_teams(self, users):
        return {
            'assembly': Equipo.objects.create(
                nombre='Ensamble',
                lider=users['warehouse'],
                creado_por=users['admin'],
                modificado_por=users['admin'],
            ),
            'finishing': Equipo.objects.create(
                nombre='Acabados',
                lider=users['warehouse'],
                creado_por=users['admin'],
                modificado_por=users['admin'],
            ),
        }

    def create_orders(self, users, products, teams):
        order_specs = (
            (
                'Cliente Demo Norte',
                'DEMO-1001',
                'PENDIENTE',
                'MENUDEO',
                products['aurora'],
                2,
                teams['assembly'],
                'Acabado de muestra para la presentacion.',
            ),
            (
                'Cliente Demo Centro',
                'DEMO-1002',
                'PRODUCCION',
                'MAYOREO',
                products['brisa'],
                1,
                teams['finishing'],
                'Preparar empaque para entrega demo.',
            ),
            (
                'Cliente Demo Sur',
                'DEMO-0999',
                'ENTREGADO',
                'MAYOREO',
                products['aurora'],
                1,
                teams['assembly'],
                'Orden historica de ejemplo.',
            ),
            (
                'Cliente Demo Oeste',
                'DEMO-0998',
                'CANCELADO',
                'MENUDEO',
                products['brisa'],
                1,
                teams['finishing'],
                'Cancelacion de ejemplo para el historial.',
            ),
        )
        for client, folio, status, sale_type, product, quantity, team, notes in order_specs:
            order = Orden.objects.create(
                vendedor=users['sales'],
                cliente=client,
                folio_cliente=folio,
                tipo_venta=sale_type,
                estatus=status,
                notas=notes,
                equipo_responsable=team,
                creado_por=users['sales'],
                modificado_por=users['admin'],
            )
            DetalleOrden.objects.create(
                orden=order,
                producto=product,
                cantidad=quantity,
                creado_por=users['sales'],
                modificado_por=users['admin'],
            )

    def create_purchase_orders(self, users, materials):
        today = date.today()
        purchase_specs = (
            (
                materials['steel'],
                '20.00',
                'Suministros Demo',
                'DEMO-PROV-001',
                today + timedelta(days=7),
                'PENDIENTE',
                False,
                users['warehouse'],
                'Pendiente de aprobacion.',
            ),
            (
                materials['paint'],
                '10.00',
                'Suministros Demo',
                'DEMO-PROV-002',
                today + timedelta(days=4),
                'APROBADO',
                False,
                users['admin'],
                'Pedido aprobado listo para recibir.',
            ),
            (
                materials['fasteners'],
                '80.00',
                'Suministros Demo',
                'DEMO-PROV-000',
                today - timedelta(days=2),
                'APROBADO',
                True,
                users['admin'],
                'Recepcion demo registrada.',
            ),
        )
        for material, quantity, provider, provider_folio, expected, status, received, creator, notes in purchase_specs:
            PedidoMaterial.objects.create(
                material=material,
                cantidad=Decimal(quantity),
                proveedor=provider,
                folio_proveedor=provider_folio,
                fecha_esperada=expected,
                estatus=status,
                recibido=received,
                notas=notes,
                creado_por=creator,
                modificado_por=users['admin'],
            )

    def create_loan(self, users, material):
        quantity = Decimal('20.00')
        material.stock_actual -= quantity
        material.modificado_por = users['warehouse']
        material.save()
        PrestamoMaterial.objects.create(
            material=material,
            cantidad=quantity,
            entregado_a='Equipo Demo',
            proyecto='Prototipo Aurora',
            creado_por=users['warehouse'],
            modificado_por=users['warehouse'],
        )
