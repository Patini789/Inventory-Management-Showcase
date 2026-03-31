from django.views.generic import View
from django.shortcuts import redirect, render
from django.db.models import F
from django.contrib.auth.mixins import LoginRequiredMixin
from inventario.models import Material, Producto, Orden, PedidoMaterial
from django.contrib.auth.forms import UserCreationForm
from django.contrib.admin.views.decorators import staff_member_required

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
        proximas_entregas = PedidoMaterial.objects.filter(recibido=False).order_by('fecha_esperada')
        
        context['proximas_entregas'] = proximas_entregas

        return render(request, 'home.html', context)
    @staff_member_required # Solo usuarios con acceso al staff (Jefe)
    def registrar_usuario(request):
        if request.method == 'POST':
            form = UserCreationForm(request.POST)
            if form.is_valid():
                form.save()
                messages.success(request, "Nuevo empleado registrado.")
                return redirect('home')
        else:
            form = UserCreationForm()
        return render(request, 'registrar_empleado.html', {'form': form})