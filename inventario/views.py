# inventario/views.py

from django.shortcuts import redirect, get_object_or_404, render
from inventario.models import Material, Orden, Producto, Iconos
from django.db.models import F
from django.contrib.auth.decorators import user_passes_test
from django.contrib import messages

# Corrección de la vista del dashboard
def dashboard_inventario(request):
    # 1. Traemos las alertas (como ya lo hacías)
    alerta_stock = Material.objects.filter(stock_actual__lte=F('stock_minimo'))
    
    # 2. Traemos TODOS los productos activos para que la tabla del HTML funcione
    productos_catalogo = Producto.objects.filter(activo=True)
    
    ordenes_activas = Orden.objects.exclude(
        estatus__in=['TERMINADO', 'ENTREGADO', 'CANCELADO']
    ).filter(activo=True).order_by('fecha_venta')
    
    # 3. Determinamos el rol (temporalmente, luego usaremos los Grupos de Django)
    # Por ahora, si es superusuario, es el jefe. Si no, asumimos que es inventario.
    rol_actual = 'Administrador del taller' if request.user.is_superuser else 'Encargado de inventario'

    # 4. Mandamos EXACTAMENTE las variables que el home.html espera
    context = {
        'alerta': alerta_stock,     # El HTML usa {% for item in alerta %}
        'productos': productos_catalogo, # El HTML usa {% for p in productos %}
        'rol': rol_actual,           # El HTML usa {% if rol == ... %}
        'ordenes_activas': ordenes_activas    # El HTML usa {% for o in ordenes %}
    }
    
    print("¡¡¡HOLA, SÍ ESTOY ENTRANDO A DASHBOARD_INVENTARIO!!!")
    return render(request, 'home.html', context)

def es_superuser(user):
    return user.is_superuser

 
   #nota: solo administradores pueden crear productos, no los encargados de inventario, para evitar errores en la creación de productos y su receta. Solo el admin puede crear productos, pero el encargado de inventario puede actualizar su estado a terminado o recibido.
@user_passes_test(lambda u: u.is_superuser) # Forma más limpia de verificar superusuario
def crear_producto(request):
    if request.method == 'POST':
        # Recogemos los datos del formulario
        nombre = request.POST.get('nombre')
        descripcion = request.POST.get('descripcion', '') # Por defecto vacío si no viene
        precio_menudeo = request.POST.get('precio_menudeo', 0)
        precio_mayoreo = request.POST.get('precio_mayoreo', 0)
        stock = request.POST.get('stock_exhibicion', 0)
        icono_id = request.POST.get('icono_representativo')
        
        # Validación: Solo guardamos si hay nombre y precio
        if nombre and precio_menudeo:
            nuevo_prod = Producto(
                nombre=nombre,
                descripcion=descripcion,
                precio_menudeo=precio_menudeo,
                precio_mayoreo=precio_mayoreo,
                stock_exhibicion=stock,
                estado='terminado'
            )
            
            # Asignamos el icono si el usuario eligió uno
            if icono_id:
                nuevo_prod.icono_representativo_id = icono_id
                
            nuevo_prod.save() # AHORA SÍ está protegido dentro del IF
            messages.success(request, f'Producto "{nombre}" creado exitosamente.')
            return redirect('home') # Asumiendo que en urls.py tu dashboard se llama 'home'
        else:
            messages.error(request, 'El nombre y el precio de menudeo son obligatorios.')

    # Si NO es un POST (es decir, solo entró a ver la página)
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
        
def avanzar_estatus_orden(request, orden_id):
    if request.method == 'POST':
        orden = get_object_or_404(Orden, id=orden_id)
        
        # Lógica de avance (máquina de estados simple)
        if orden.estatus == 'PENDIENTE':
            orden.estatus = 'PRODUCCION'
            messages.success(request, f'Orden #{orden.id} iniciada en producción.')
        elif orden.estatus == 'PRODUCCION':
            orden.estatus = 'TERMINADO'
            messages.success(request, f'Orden #{orden.id} terminada exitosamente.')
        elif orden.estatus == 'TERMINADO':
            orden.estatus = 'ENTREGADO'
            messages.success(request, f'Orden #{orden.id} marcada como entregada.')
            
        orden.save()
        
    return redirect('home') # Los devolvemos al dashboard