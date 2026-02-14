import django
from django.shortcuts import redirect, get_object_or_404, render
from inventario.models import Material, Producto, Iconos
from django.db.models import F
from django.contrib.auth.decorators import user_passes_test
from django.contrib import messages

# Create your views here.
def dasboard_inventario(request):
    # Filtramos solo los materiales que están por debajo del mínimo definido
    alerta_stock = Material.objects.filter(stock_actual__lte=F('stock_minimo'))
    
    return render(request, 'core/dashboard.html', {
        'alertas': alerta_stock
    })

def es_superuser(user):
    return user.is_superuser

 
   #nota: solo administradores pueden crear productos, no los encargados de inventario, para evitar errores en la creación de productos y su receta. Solo el admin puede crear productos, pero el encargado de inventario puede actualizar su estado a terminado o recibido.
@user_passes_test(es_superuser)
def crear_producto(request):
    if request.method == 'POST':
        descripcion = request.POST.get('descripcion')
        stock = request.POST.get('stock_exhibicion', 0)
        nombre = request.POST.get('nombre')
        precio_menudeo = request.POST.get('precio_menudeo')
        precio_mayoreo = request.POST.get('precio_mayoreo')
        icono_id = request.POST.get('icono_representativo')
        
        # Validación básica
        if nombre and precio_menudeo:
            nuevo_prod = Producto(
                nombre=nombre,
                precio_menudeo=precio_menudeo,
                precio_mayoreo=precio_mayoreo,
                stock_exhibicion=request.POST.get('stock', 0),
                estado='terminado' # O el estado que prefieras por defecto
                )
        if icono_id:
            nuevo_prod.icono_representativo_id = icono_id
            
        nuevo_prod.save()
        messages.success(request, f'Producto "{nombre}" creado exitosamente.')
        return redirect('home') # O a tu lista de inventario
        # GET: Mostrar el formulario
    iconos = Iconos.objects.filter(activo=True)
    return render(request, 'crear_producto.html', {'iconos': iconos})


# --- VISTA PARA "BORRAR" (Solo Admin) ---
@user_passes_test(es_superuser)
def eliminar_producto(request, pk):
    # Buscamos el producto, si no existe da error 404
    producto = get_object_or_404(Producto, pk=pk)
    
    # NO lo borramos (delete), solo lo desactivamos
    producto.activo = False
    producto.save()
    
    messages.warning(request, f'El producto "{producto.nombre}" ha sido desactivado y ya no se podrá vender.')
    return redirect('home') # O a donde tengas tu lista de productos


def actualizar_estado_producto(request, pk):
    producto = get_object_or_404(Producto, pk=pk)
    
    if request.method == 'POST':
        nuevo_estado = request.POST.get('estado')
        producto.estado = nuevo_estado
        producto.save()
        return redirect('almacen')
        
