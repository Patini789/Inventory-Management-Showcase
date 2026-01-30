from django.db import models
from django.contrib.auth.models import User # Usaremos el sistema de usuarios de Django

"""
TODO Usar sqlite para debug
TODO Crear tablas principales: 
- Usuarios
- Materiales
- Productos
- Equipos

TODO asignar permisos y autentificacion:
- Jefe: Permiso total
- Vendedoras: Solo ventas y precios
- Almacen: Solo inventario y status de pedido.

TODO definir una lista de materiales, que el admin pueda agregar mas pero el de 
inventario solo pueda escoger de esa lista
TODO Relacionar la base de datos en cascada de esos materiales

NOTA: Nada se borra solo se desactiva la vista,
no se admiten imagenes al servidor a menos que el cliente lo pida

--------------------------Esto esta vibecodeado, es testing -------------------------------------
"""

# --- 1. MATERIA PRIMA (Almacén) ---
class Material(models.Model):
    nombre = models.CharField(max_length=100)
    precio_costo = models.DecimalField(max_digits=10, decimal_places=2, help_text="Costo por unidad de medida")
    unidad_medida = models.CharField(max_length=20, help_text="Ej: Metros, Litros, Unidades")
    stock_actual = models.DecimalField(max_digits=10, decimal_places=2)
    stock_minimo = models.DecimalField(max_digits=10, decimal_places=2, help_text="Punto para lanzar alerta")

    def esta_bajo_minimo(self):
        # Esto resuelve: "Avisar de mínimos"
        return self.stock_actual <= self.stock_minimo

    def __str__(self):
        return f"{self.nombre} ({self.stock_actual} {self.unidad_medida})"

# --- 2. PRODUCTO FINAL (Lo que se vende) ---
class Producto(models.Model):
    nombre = models.CharField(max_length=100)
    # Resuelve: "Jefe revisar precios" y "Actualizar precio material"
    precio_mayoreo = models.DecimalField(max_digits=10, decimal_places=2)
    precio_menudeo = models.DecimalField(max_digits=10, decimal_places=2)
    
    # Resuelve: "Mano de obra" (costo fijo por producto o calculado)
    costo_mano_obra = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    
    # Resuelve: "Brindar un stock de exhibición"
    stock_exhibicion = models.IntegerField(default=0)
    
    def __str__(self):
        return self.nombre

# --- 3. LA RECETA (Relación Material <-> Producto) ---
# Esto es CRUCIAL. Define cuánto material gasta cada producto.
# Resuelve: "Lista de materiales y costo de material"
class Receta(models.Model):
    producto = models.ForeignKey(Producto, on_delete=models.CASCADE, related_name='materiales')
    material = models.ForeignKey(Material, on_delete=models.PROTECT)
    cantidad_usada = models.DecimalField(max_digits=10, decimal_places=2, help_text="Cuánto de este material usa 1 producto")

    def costo_parcial(self):
        return self.cantidad_usada * self.material.precio_costo

# --- 4. ORDENES / VENTAS ---
class Orden(models.Model):
    # Resuelve: "Estatus (entregado, ensamblaje, etc)"
    ESTATUS_CHOICES = [
        ('PENDIENTE', 'Pendiente'),
        ('ENSAMBLAJE', 'En Ensamblaje'), # Aquí entran los "Equipos"
        ('TERMINADO', 'Terminado'),
        ('ENTREGADO', 'Entregado'),
    ]
    
    TIPO_PRECIO = [
        ('MAYOREO', 'Mayoreo'),
        ('MENUDEO', 'Menudeo'),
    ]

    # Resuelve: "Vincular a ventas de cada una (vendedoras)"
    vendedor = models.ForeignKey(User, on_delete=models.SET_NULL, null=True)
    producto = models.ForeignKey(Producto, on_delete=models.PROTECT)
    cantidad = models.IntegerField()
    fecha_venta = models.DateTimeField(auto_now_add=True)
    
    tipo_venta = models.CharField(max_length=10, choices=TIPO_PRECIO, default='MENUDEO')
    estatus = models.CharField(max_length=20, choices=ESTATUS_CHOICES, default='PENDIENTE')
    
    # Resuelve: "Se administra por equipos" (Opcional, si quieres asignar un equipo de trabajo)
    equipo_responsable = models.CharField(max_length=50, blank=True, null=True, help_text="Equipo A, B, etc.")

    @property
    def total_venta(self):
        # Calcula el precio automáticamente según si es Mayoreo o Menudeo
        precio_unitario = self.producto.precio_mayoreo if self.tipo_venta == 'MAYOREO' else self.producto.precio_menudeo
        return precio_unitario * self.cantidad