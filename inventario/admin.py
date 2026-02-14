from django.contrib import admin
from .models import Material, Producto, Receta, Orden, Iconos, Equipo, DetalleOrden

class DetalleOrdenInline(admin.TabularInline):
    model = DetalleOrden
    extra = 1

class OrdenAdmin(admin.ModelAdmin):
    inlines = [DetalleOrdenInline]
    list_display = ('id', 'cliente', 'estatus', 'total_orden')


admin.site.register(Material)
admin.site.register(Producto)
admin.site.register(Receta)
admin.site.register(Orden)
admin.site.register(Iconos)
admin.site.register(Equipo)



