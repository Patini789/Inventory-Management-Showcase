from django.contrib import admin
from .models import Material, PedidoMaterial, Producto, PrestamoMaterial, Receta, Orden, Iconos, Equipo, DetalleOrden

# 1. Definimos una clase BASE de auditoría
class BaseAuditoriaAdmin(admin.ModelAdmin):
    # Campos que queremos en TODOS los modelos que hereden de aquí
    list_display_audit = ('creado_por', 'modificado_por', 'fecha_modificacion')
    readonly_fields = ('creado_por', 'modificado_por')

# --- INLINES ---
class DetalleOrdenInline(admin.TabularInline):
    model = DetalleOrden
    extra = 1

class RecetaInline(admin.TabularInline):
    model = Receta
    extra = 1
    autocomplete_fields = ['material']

# --- ADMINS PERSONALIZADOS (Heredando de BaseAuditoriaAdmin) ---

@admin.register(PedidoMaterial)
class PedidoMaterialAdmin(BaseAuditoriaAdmin):
    list_display = ('material', 'cantidad', 'fecha_esperada', 'recibido', 'activo') + BaseAuditoriaAdmin.list_display_audit
    list_filter = ('recibido', 'fecha_esperada', 'activo')
    search_fields = ('material__nombre', 'notas')
    list_editable = ('recibido',)

@admin.register(Orden)
class OrdenAdmin(BaseAuditoriaAdmin):
    inlines = [DetalleOrdenInline]
    list_display = ('id', 'cliente', 'estatus', 'total_orden') + BaseAuditoriaAdmin.list_display_audit

@admin.register(Producto)
class ProductoAdmin(BaseAuditoriaAdmin):
    list_display = ('nombre', 'precio_menudeo', 'activo') + BaseAuditoriaAdmin.list_display_audit
    inlines = [RecetaInline]

@admin.register(Material)
class MaterialAdmin(BaseAuditoriaAdmin):
    search_fields = ['nombre']
    list_display = ('nombre', 'stock_actual', 'unidad_medida') + BaseAuditoriaAdmin.list_display_audit

# --- REGISTROS SIMPLES ---
admin.site.register(Iconos)
admin.site.register(Equipo)
admin.site.register(Receta)
admin.site.register(PrestamoMaterial)