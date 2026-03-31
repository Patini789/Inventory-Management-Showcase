from django.urls import path
from . import views

urlpatterns = [
    # Dashboard específico de inventario (si lo usas separado del home)
    path('dashboard/', views.dashboard_inventario, name='dashboard_inventario'),
    
    # Rutas de productos
    path('producto/nuevo/', views.crear_producto, name='crear_producto'),
    path('producto/estado/<int:pk>/', views.actualizar_estado_producto, name='actualizar_estado'),
    path('producto/eliminar/<int:pk>/', views.eliminar_producto, name='eliminar_producto'),
    path('producto/nuevo/', views.crear_producto, name='crear_producto'),
    path('orden/avanzar/<int:orden_id>/', views.avanzar_estatus_orden, name='avanzar_orden'),
]