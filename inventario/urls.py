# inventario/urls.py
from django.urls import path
from . import views

urlpatterns = [
    path('ordenes/', views.lista_ordenes_view, name='lista_ordenes'),
    path('llegadas/', views.llegadas_material_view, name='llegadas_material'),
    path('catalogo/', views.catalogo_productos_view, name='catalogo_productos'),
    
    
    # --- PRODUCTOS ---
    path('producto/nuevo/', views.crear_producto, name='crear_producto'),
    path('producto/estado/<int:pk>/', views.actualizar_estado_producto, name='actualizar_estado'),
    path('producto/eliminar/<int:pk>/', views.eliminar_producto, name='eliminar_producto'),
    
    # --- ÓRDENES ---
    path('orden/avanzar/<int:orden_id>/', views.avanzar_estatus_orden, name='avanzar_orden'),
    path('orden/retroceder/<int:orden_id>/', views.retroceder_estatus_orden, name='retroceder_orden'),
    path('orden/historial/', views.historial_ordenes, name='historial_ordenes'),
    path('ventas/nueva/', views.crear_venta, name='crear_venta'),

    # --- MATERIALES / INVENTARIO ---
    path('material/recibir/<int:pedido_id>/', views.recibir_pedido_material, name='recibir_pedido_material'),

    # --- MATERIALES / PEDIDOS A PROVEDORES ---
    path('material/historial/', views.historial_pedidos_material, name='historial_pedidos_material'),
    path('material/pedir/', views.solicitar_material, name='solicitar_material'),
    path('material/agregar/', views.agregar_material, name='agregar_material'),
    path('producto/receta/<int:producto_id>/', views.gestionar_receta, name='gestionar_receta'),
    path('orden/cancelar/<int:orden_id>/', views.cancelar_orden, name='cancelar_orden'),
    path('inventario/print/', views.inventario_print, name='inventario_print'), 
    path('producto/receta/quitar/<int:receta_id>/', views.eliminar_ingrediente, name='eliminar_ingrediente'),
    path('material/alertas/', views.alertas_material_view, name='alertas_material'),
    path('material/stock/ajustar/<int:material_id>/', views.actualizar_stock_material, name='actualizar_stock_material'),
    path('material/precios/', views.gestionar_precios, name='gestionar_precios'),
    path('producto/precios/actualizar/<int:producto_id>/', views.actualizar_precios_producto, name='actualizar_precios_producto'),
    path('material/pedido/<int:pedido_id>/aprobar/', views.aprobar_pedido, name='aprobar_pedido'),
    path('material/pedido/<int:pedido_id>/rechazar/', views.rechazar_pedido, name='rechazar_pedido'),
    path('producto/producir-stock/', views.producir_para_stock, name='producir_para_stock'),
    path('material/prestar/', views.prestar_material, name='prestar_material'),
    path('material/prestamos/historial/', views.historial_prestamos, name='historial_prestamos'),
]