#inventario/models.py
from decimal import Decimal

from django.db import models, transaction
from django.contrib.auth.models import User # Usaremos el sistema de usuarios de Django
from django.core.validators import MaxValueValidator, MinValueValidator

"""
NOTA: Nada se borra solo se desactiva la vista,
no se admiten imagenes al servidor a menos que el cliente lo pida
"""
class ModeloBase(models.Model):
    """
    Clase abstracta para manejar el 'Soft Delete' y Auditoría.
    """
    activo = models.BooleanField(default=True, verbose_name="Activo / Visible")
    fecha_creacion = models.DateTimeField(auto_now_add=True)
    fecha_modificacion = models.DateTimeField(auto_now=True)
    
    # NUEVOS CAMPOS DE AUDITORÍA
    creado_por = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    modificado_por = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='+')

    class Meta:
        abstract = True

# --- 1. EQUIPOS Y USUARIOS ---
class Equipo(ModeloBase):
    """
    Define los equipos de trabajo (Ej: Corte, Ensamblaje, Pintura).
    """
    nombre = models.CharField(max_length=50, unique=True)
    lider = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name="equipos_liderados")

    def __str__(self):
        return self.nombre

# --- 2. MATERIA PRIMA (Almacén) ---
class Material(ModeloBase):
    METROS = 'MT'
    LITROS = 'LT'
    UNIDADES = 'UN'
    KILOGRAMOS = 'KG'

    UNIDAD_CHOICES = [
        (METROS, 'Metros'),
        (LITROS, 'Litros'),
        (UNIDADES, 'Unidades'),
        (KILOGRAMOS, 'Kilogramos'),
    ]

    nombre = models.CharField(max_length=100)
    precio_costo = models.DecimalField(max_digits=10, decimal_places=2, help_text="Costo actual de compra")
    unidad_medida = models.CharField(max_length=2, choices=UNIDAD_CHOICES, default=UNIDADES)
    
    stock_actual = models.DecimalField(
        max_digits=12, 
        decimal_places=2, 
        default=0,
        validators=[
            MinValueValidator(0),
            MaxValueValidator(9999999999.99)
        ]
    )
    stock_minimo = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=5,
        validators=[MinValueValidator(0)],
        help_text="Alerta si baja de esto",
    )

    class Meta:
        verbose_name_plural = "Materiales"
        constraints = [
            models.CheckConstraint(
                condition=models.Q(stock_actual__gte=0),
                name="material_stock_actual_non_negative",
            ),
            models.CheckConstraint(
                condition=models.Q(stock_minimo__gte=0),
                name="material_stock_minimo_non_negative",
            ),
        ]

    @property
    def stock_necesario(self):
        """
        Calcula dinámicamente cuánto material está "apartado" o se requiere 
        para fabricar los carritos de las órdenes activas.
        """
        from django.db.models import Sum
        total_necesario = 0
        
        # Recorremos todas las recetas en las que se utiliza este material
        for receta in self.receta_set.filter(activo=True):
            # Sumamos cuántos de ESE producto se han pedido en órdenes activas
            pedidos = receta.producto.detalleorden_set.filter(
                orden__estatus__in=['PENDIENTE', 'PRODUCCION'],
                orden__activo=True,
                activo=True
            ).aggregate(total_pedido=Sum('cantidad'))
            
            cantidad_productos_pedidos = pedidos['total_pedido'] or 0
            
            # Multiplicamos la cantidad de productos a hacer x la cantidad de material que lleva la receta
            total_necesario += (cantidad_productos_pedidos * receta.cantidad_usada)
            
        return total_necesario

    @property
    def stock_disponible(self):
        """
        Es el stock real que queda libre para nuevas órdenes.
        Si hay 10 en almacén y se necesitan 8, disponibles = 2.
        """
        return self.stock_actual - self.stock_necesario

    def esta_bajo_minimo(self):
        # Ahora la alerta es mucho más inteligente: te avisa si el stock LIBRE cae por debajo del mínimo
        return self.stock_disponible <= self.stock_minimo

    def __str__(self):
        return f"{self.nombre} ({self.stock_actual} {self.unidad_medida})"

# --- 3. PRODUCTO FINAL ---
class Producto(ModeloBase):
    nombre = models.CharField(max_length=100)
    sku = models.CharField(max_length=20, unique=True, null=True, blank=True, help_text="Código único de producto")
    
    # Precios
    precio_mayoreo = models.DecimalField(max_digits=10, decimal_places=2)
    precio_menudeo = models.DecimalField(max_digits=10, decimal_places=2)
    costo_mano_obra = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    
    stock_exhibicion = models.IntegerField(
        default=0,
        validators=[MinValueValidator(0)],
        verbose_name="Stock en Exibición",
    )

    icono_representativo = models.ForeignKey('Iconos', on_delete=models.SET_NULL, null=True, blank=True)

    #estado = models.CharField(max_length=20, choices=ESTADOS_CHOICES, default='proceso')
    descripcion = models.TextField(blank=True, null=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=models.Q(stock_exhibicion__gte=0),
                name="producto_stock_exhibicion_non_negative",
            ),
        ]

    def __str__(self):
        return self.nombre

    def calcular_costo_materiales(self):
        # Suma el costo de todos los materiales en la receta
        total = sum([item.costo_parcial() for item in self.receta.filter(activo=True)])
        return total

# --- 4. LA RECETA (Ingredientes) ---
class Receta(ModeloBase):
    """
    Tabla intermedia. Un producto puede tener MUCHOS materiales.
    Ejemplo: Silla -> (Madera, 2m), (Tornillos, 8un), (Barniz, 0.5lt)
    """
    producto = models.ForeignKey(Producto, on_delete=models.CASCADE, related_name='receta')
    material = models.ForeignKey(Material, on_delete=models.PROTECT) # Si borras el material, no rompes la receta, te avisa.
    cantidad_usada = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
    )

    class Meta:
        unique_together = ('producto', 'material') # Evita duplicar el mismo material en un producto
        constraints = [
            models.CheckConstraint(
                condition=models.Q(cantidad_usada__gt=0),
                name="receta_cantidad_positive",
            ),
        ]

    def costo_parcial(self):
        return self.cantidad_usada * self.material.precio_costo

    def __str__(self):
        return f"{self.producto.nombre} usa {self.cantidad_usada} de {self.material.nombre}"

# --- 5. ORDENES (La Venta / "Header") ---
class Orden(ModeloBase):
    ESTATUS_CHOICES = [
        ('PENDIENTE', 'Ensamble'),
        ('PRODUCCION', 'Empacado'),
        ('TERMINADO', 'En Almacén'),
        ('ENTREGADO', 'Entregado'),
        ('CANCELADO', 'Cancelado'),
    ]
    
    TIPO_PRECIO = [
        ('MAYOREO', 'Mayoreo'),
        ('MENUDEO', 'Menudeo'),
    ]

    vendedor = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name="ventas")
    cliente = models.CharField(max_length=100, default="Público General")
    fecha_venta = models.DateTimeField(auto_now_add=True)
    tipo_venta = models.CharField(max_length=10, choices=TIPO_PRECIO, default='MENUDEO')
    estatus = models.CharField(max_length=20, choices=ESTATUS_CHOICES, default='PENDIENTE')
    folio_cliente = models.CharField(max_length=50, blank=True, null=True, help_text="Folio o número de orden interno del cliente")
    notas = models.TextField(blank=True, null=True, help_text="Instrucciones especiales, color, o detalles del cliente")
    
    # Asignación de equipo responsable de esta orden
    equipo_responsable = models.ForeignKey(Equipo, on_delete=models.SET_NULL, null=True, blank=True)

    class Meta:
        verbose_name_plural = "Ordenes de Trabajo"

    @property
    def total_orden(self):
        return sum([item.subtotal for item in self.detalles.filter(activo=True)])

    def __str__(self):
        return f"Orden #{self.id} - {self.cliente} ({self.estatus})"
    iva_porcentaje = models.DecimalField(max_digits=5, decimal_places=2, default=16.00, help_text="Porcentaje de IVA a aplicar")
    
    @property
    def subtotal_antes_iva(self):
        return sum([item.subtotal for item in self.detalles.filter(activo=True)])

    @property
    def total_iva(self):
        return self.subtotal_antes_iva * (self.iva_porcentaje / 100)

    @property
    def total_con_iva(self):
        return self.subtotal_antes_iva + self.total_iva

# --- 6. DETALLE DE ORDEN (Items individuales) ---
class DetalleOrden(ModeloBase):
    orden = models.ForeignKey(Orden, on_delete=models.CASCADE, related_name='detalles')
    producto = models.ForeignKey(Producto, on_delete=models.PROTECT)
    cantidad = models.IntegerField(validators=[MinValueValidator(1)])
    
    precio_unitario_congelado = models.DecimalField(max_digits=10, decimal_places=2, blank=True)
    # NUEVO: Congelamos el costo de los materiales al momento de la venta
    costo_materiales_congelado = models.DecimalField(max_digits=10, decimal_places=2, blank=True, null=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=models.Q(cantidad__gt=0),
                name="detalleorden_cantidad_positive",
            ),
        ]

    def save(self, *args, **kwargs):
        if not self.precio_unitario_congelado:
            if self.orden.tipo_venta == 'MAYOREO':
                self.precio_unitario_congelado = self.producto.precio_mayoreo
            else:
                self.precio_unitario_congelado = self.producto.precio_menudeo
        
        # NUEVO: Guardamos cuánto costaba fabricarlo exactamente hoy
        if not self.costo_materiales_congelado:
            self.costo_materiales_congelado = self.producto.calcular_costo_materiales()
            
        super().save(*args, **kwargs)

    @property
    def subtotal(self):
        return self.cantidad * self.precio_unitario_congelado

    def __str__(self):
        return f"{self.cantidad}x {self.producto.nombre}"
    

class Iconos(ModeloBase):
    nombre = models.CharField(max_length=100)
    # Lista de iconos predefinidos para elegir
    ICONOS_CHOICES = [
        ('bi-box', 'Caja'),
        ('bi-cart', 'Carrito'),
        ('bi-tools', 'Herramientas'),
        ('bi-truck', 'Camión'),
    ]
    icono = models.CharField(max_length=50, choices=ICONOS_CHOICES, default='bi-box')
    
class PedidoMaterial(ModeloBase):
    ESTATUS_COMPRA = [
        ('PENDIENTE', 'Pendiente de Aprobación'),
        ('APROBADO', 'Aprobado'),
        ('RECHAZADO', 'Rechazado'),
    ]
    estatus = models.CharField(max_length=20, choices=ESTATUS_COMPRA, default='PENDIENTE')
    material = models.ForeignKey(Material, on_delete=models.CASCADE)
    cantidad = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
    )
    proveedor = models.CharField(max_length=150, blank=True, null=True, help_text="Nombre de la empresa o proveedor")
    folio_proveedor = models.CharField(max_length=50, blank=True, null=True)
    fecha_esperada = models.DateField(help_text="¿Cuándo llega el material?")
    recibido = models.BooleanField(default=False)
    notas = models.TextField(blank=True, null=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=models.Q(cantidad__gt=0),
                name="pedidomaterial_cantidad_positive",
            ),
        ]

    def save(self, *args, **kwargs):
        with transaction.atomic():
            if self.pk:
                estado_anterior = PedidoMaterial.objects.select_for_update().get(pk=self.pk).recibido
                if not estado_anterior and self.recibido:
                    material = Material.objects.select_for_update().get(pk=self.material_id)
                    material.stock_actual += self.cantidad
                    material.save()
                    self.material = material

            super().save(*args, **kwargs)

    def __str__(self):#agregue         folio #{self.id} |         01/04/2026
        return f"Folio #{self.id} | {self.cantidad} {self.material.nombre} - Llega el {self.fecha_esperada}"


class PrestamoMaterial(ModeloBase):
    material = models.ForeignKey(Material, on_delete=models.CASCADE)
    cantidad = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
    )
    entregado_a = models.CharField(max_length=150, verbose_name="Recibe (Persona)")
    proyecto = models.CharField(max_length=150, help_text="Ej: Carrito de hotdogs")
    
    class Meta:
        verbose_name_plural = "Historial de Préstamos"
        constraints = [
            models.CheckConstraint(
                condition=models.Q(cantidad__gt=0),
                name="prestamomaterial_cantidad_positive",
            ),
        ]

    def __str__(self):
        return f"Folio #{self.id} | {self.material.nombre} para {self.proyecto}"
