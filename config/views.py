# config/views.py

from django.views.generic import View
from django.shortcuts import redirect, render
from django.db.models import F
from django.contrib.auth.mixins import LoginRequiredMixin
from inventario.models import Material, Producto, Orden, PedidoMaterial
from django.contrib.auth.forms import UserCreationForm
from django.contrib.admin.views.decorators import staff_member_required
from django.contrib import messages # Importante para que los messages.success funcionen

class HomeView(LoginRequiredMixin, View):
    login_url = 'login/' # Redirige aquí si no están logueados
    
    def get(self, request, *args, **kwargs):
        user = request.user
        context = {}
    
        # 1. Hacemos la consulta de los carritos que hay que fabricar
        ordenes_activas = Orden.objects.exclude(
            estatus__in=['TERMINADO', 'ENTREGADO', 'CANCELADO']
        ).filter(activo=True).order_by('fecha_venta')

        # 2. Consultamos las próximas entregas (se usará para Jefe e Inventario)
        proximas_entregas = PedidoMaterial.objects.filter(recibido=False).order_by('fecha_esperada')

        # 3. Asignamos variables según el rol
        
        # --- ADMINISTRADOR DEL TALLER (JEFE) ---
        if user.is_superuser or user.groups.filter(name='Jefe').exists():
            context['rol'] = 'Jefe'  # ACUALIZADO para que funcione el HTML
            context['alerta'] = Material.objects.filter(stock_actual__lte=F('stock_minimo'))
            context['productos'] = Producto.objects.filter(activo=True)
            context['ordenes_activas'] = ordenes_activas 
            context['proximas_entregas'] = proximas_entregas # AGREGADO
            
        # --- USUARIO DE INVENTARIO (ALMACÉN) ---
        elif user.groups.filter(name='Inventario').exists() or user.groups.filter(name='Almacen').exists():
            context['rol'] = 'Almacen' # ACUALIZADO para que funcione el HTML
            context['alerta'] = Material.objects.filter(stock_actual__lte=F('stock_minimo')) 
            context['productos'] = Producto.objects.filter(activo=True)
            context['ordenes_activas'] = ordenes_activas
            context['proximas_entregas'] = proximas_entregas # AGREGADO

        # --- USUARIO DE VENTAS ---
        elif user.groups.filter(name='Ventas').exists() or user.groups.filter(name='Vendedoras').exists():
            context['rol'] = 'Vendedoras' # ACUALIZADO para que funcione el HTML
            # falta la logica de ventas, comisiones, etc. 
            # (A ellos no les mandamos las ordenes del taller, sino sus propias ventas)

        else:
             context['rol'] = 'Invitado'

        return render(request, 'home.html', context)