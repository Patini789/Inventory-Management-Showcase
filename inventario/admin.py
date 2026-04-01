from django.contrib import admin
from .models import Material, PedidoMaterial, Producto, Receta, Orden, Iconos, Equipo, DetalleOrden

# --- INLINES ---
class DetalleOrdenInline(admin.TabularInline):
    model = DetalleOrden
    extra = 1

@admin.register(PedidoMaterial)
class PedidoMaterialAdmin(admin.ModelAdmin):
    # Columnas que se verán en la tabla principal del admin
    list_display = ('material', 'cantidad', 'fecha_esperada', 'recibido', 'activo')
    
    # Filtros laterales para encontrar pedidos rápido
    list_filter = ('recibido', 'fecha_esperada', 'activo')
    
    # Barra de búsqueda (buscará por el nombre del material o en las notas)
    search_fields = ('material__nombre', 'notas')
    
    # Permite editar el checkbox de 'recibido' directamente desde la tabla sin entrar al detalle
    list_editable = ('recibido',)

class RecetaInline(admin.TabularInline):
    model = Receta
    extra = 1
    autocomplete_fields = ['material'] # Esto te dará un buscador si tienes muchos materiales

# --- ADMINS PERSONALIZADOS ---
class OrdenAdmin(admin.ModelAdmin):
    inlines = [DetalleOrdenInline]
    list_display = ('id', 'cliente', 'estatus', 'total_orden')

class ProductoAdmin(admin.ModelAdmin):
    list_display = ('nombre', 'precio_menudeo', 'activo')
    inlines = [RecetaInline] # Aquí conectamos la receta al producto

class MaterialAdmin(admin.ModelAdmin):
    search_fields = ['nombre'] # Necesario para que el autocomplete de la receta funcione
    list_display = ('nombre', 'stock_actual', 'unidad_medida')


# --- REGISTROS ---
# Fíjate cómo ahora le pasamos la configuración personalizada a cada uno
admin.site.register(Orden, OrdenAdmin)
admin.site.register(Producto, ProductoAdmin)
admin.site.register(Material, MaterialAdmin)

# Los que no necesitan configuración especial se registran normal
admin.site.register(Receta)
admin.site.register(Iconos)
admin.site.register(Equipo)