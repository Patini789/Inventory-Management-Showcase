from django.views.generic import View
from django.shortcuts import redirect, render
from django.db.models import F
from django.contrib.auth.mixins import LoginRequiredMixin

# ¡OJO AQUÍ! Agregamos la importación de Orden
from inventario.models import Material, Producto, Orden 

class HomeView(LoginRequiredMixin, View):
    login_url = 'login/' # Redirige aquí si no están logueados
    
    def get(self, request, *args, **kwargs):
        user = request.user
        context = {}

        # 1. Hacemos la consulta de los carritos que hay que fabricar
        ordenes_activas = Orden.objects.exclude(
            estatus__in=['TERMINADO', 'ENTREGADO', 'CANCELADO']
        ).filter(activo=True).order_by('fecha_venta')

        # 2. Asignamos variables según el rol
        # --- ADMINISTRADOR DEL TALLER ---
        if user.is_superuser:
            context['rol'] = 'Administrador del taller'
            context['alerta'] = Material.objects.filter(stock_actual__lte=F('stock_minimo'))
            context['productos'] = Producto.objects.filter(activo=True)
            context['ordenes_activas'] = ordenes_activas 
            
        # --- USUARIO DE INVENTARIO ---
        elif user.groups.filter(name='Inventario').exists():
            context['rol'] = 'Encargado de inventario'
            context['alerta'] = Material.objects.filter(stock_actual__lte=F('stock_minimo')) 
            context['productos'] = Producto.objects.filter(activo=True)
            context['ordenes_activas'] = ordenes_activas

        # --- USUARIO DE VENTAS ---
        elif user.groups.filter(name='Ventas').exists():
            context['rol'] = 'Vendedor@'
            # falta la logica de ventas, comisiones, etc. 
            # (A ellos no les mandamos las ordenes del taller, sino sus propias ventas)

        return render(request, 'home.html', context)