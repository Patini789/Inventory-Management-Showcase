from django.views.generic import View
from django.shortcuts import redirect, render
from django.db.models import F
from inventario.models import Material
from django.contrib.auth.mixins import LoginRequiredMixin
from inventario.models import Producto

class HomeView(LoginRequiredMixin, View):
    login_url = 'login/' # Redirige aquí si no están logueados
    def get(self, request, *args, **kwargs):
        user = request.user
        context = {

        }
        #administrador del taller 
        if user.is_superuser:
            context['rol'] = 'Administrador del taller'
            context['alerta'] = Material.objects.filter(stock_actual__lte=F('stock_minimo'))
            # Traemos todos los productos activos para mostrarlos en la lista
            context['productos'] = Producto.objects.filter(activo=True)
        #usuario de inventario
        elif user.groups.filter(name='Inventario').exists():
            context['rol'] = 'Encargado de inventario'
            context['alerta'] = Material.objects.filter(stock_actual__lte=F('stock_minimo')) 
        #usuario de ventas
        elif user.groups.filter(name='Ventas').exists():
            context['rol'] = 'Vendedor@'
            #falta la logica de ventas, comisiones, etc


        return render(request, 'home.html', context)
    
