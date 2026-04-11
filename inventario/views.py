# inventario/views.py
from django.shortcuts import redirect, get_object_or_404, render
from inventario.models import Material, Orden, Producto, Iconos, PedidoMaterial, Receta
from django.db.models import F
from django.contrib.auth.decorators import user_passes_test
from django.contrib import messages
from django.utils import timezone

"""
TODO se necesita que todo lo que se pida lleve el nombre del usuario que lo hizo, para tener un mejor control de quién hizo qué. 
Esto se puede hacer con request.user.username y guardarlo en un campo adicional en cada modelo 
(Ej: creado_por, modificado_por) o simplemente mostrarlo en los logs de admin.

Tanto como pedir material, crear producto, actualizar estado, avanzar orden, etc.
"""

def es_jefe(user):
    return user.is_superuser or user.groups.filter(name='Jefe').exists()

def es_almacen(user):
    return es_jefe(user) or user.groups.filter(name='Almacen').exists()

def es_ventas(user):
    return es_jefe(user) or user.groups.filter(name='Vendedoras').exists()

@user_passes_test(es_jefe)
def crear_producto(request):
    if request.method == 'POST':
        nombre = request.POST.get('nombre')
        descripcion = request.POST.get('descripcion', '')
        precio_menudeo = request.POST.get('precio_menudeo', 0)
        precio_mayoreo = request.POST.get('precio_mayoreo', 0)
        stock = request.POST.get('stock_exhibicion', 0)
        icono_id = request.POST.get('icono_representativo')
        
        if nombre and precio_menudeo:
            nuevo_prod = Producto(
                nombre=nombre,
                descripcion=descripcion,
                precio_menudeo=precio_menudeo,
                precio_mayoreo=precio_mayoreo,
                stock_exhibicion=stock,
                creado_por=request.user,# Nuevos para logs
                modificado_por=request.user# 
            )
            
            if icono_id:
                nuevo_prod.icono_representativo_id = icono_id
                
            nuevo_prod.save()
            messages.success(request, f'Producto "{nombre}" creado exitosamente.')
            return redirect('catalogo_productos') 
        else:
            messages.error(request, 'El nombre y el precio de menudeo son obligatorios.')
    rol_actual = 'Jefe' if es_jefe(request.user) else 'Almacen'
    iconos = Iconos.objects.filter(activo=True)
    return render(request, 'crear_producto.html', {'iconos': iconos, 'rol': rol_actual})

@user_passes_test(es_jefe)
def agregar_material(request):
    if request.method == 'POST':
        nombre = request.POST.get('nombre')
        unidad = request.POST.get('unidad_medida')
        precio_costo = request.POST.get('precio_costo')
        stock_minimo = request.POST.get('stock_minimo', 5)
        stock_inicial = request.POST.get('stock_inicial', 0)

        if nombre and precio_costo:
            Material.objects.create(
                nombre=nombre,
                unidad_medida=unidad,
                precio_costo=precio_costo,
                stock_minimo=stock_minimo,
                stock_actual=stock_inicial,
                creado_por=request.user,# Nuevos para logs
                modificado_por=request.user#
            )
            messages.success(request, f'Material "{nombre}" agregado exitosamente.')
            return redirect('inventario_print')

    rol_actual = 'Jefe' if es_jefe(request.user) else 'Almacen'
    return render(request, 'agregar_material.html', {'unidades': Material.UNIDAD_CHOICES, 'rol': rol_actual})

# ==========================================
# AJUSTAR INVENTARIO FÍSICO (Solo Jefe)
# ==========================================
@user_passes_test(es_jefe)
def actualizar_stock_material(request, material_id):
    if request.method == 'POST':
        material = get_object_or_404(Material, id=material_id)
        nuevo_stock = request.POST.get('nuevo_stock')

        if nuevo_stock is not None:
            try:
                # Guardamos el nuevo stock y actualizamos la auditoría
                material.stock_actual = float(nuevo_stock)
                material.modificado_por = request.user
                material.save()
                messages.success(request, f'El stock de "{material.nombre}" fue ajustado a {nuevo_stock} {material.unidad_medida}.')
            except ValueError:
                messages.error(request, 'El valor ingresado no es válido.')

    return redirect('inventario_print')

# ==========================================
# GESTIONAR PRECIOS DE MATERIALES (Solo Jefe)
# ==========================================
@user_passes_test(es_jefe)
def gestionar_precios(request):
    if request.method == 'POST':
        # Recorremos todos los datos que llegaron del formulario
        for clave, valor in request.POST.items():
            # Buscamos los inputs que nombramos como "precio_1", "precio_2", etc.
            if clave.startswith('precio_'):
                material_id = clave.split('_')[1] # Extraemos el ID del material
                try:
                    material = Material.objects.get(id=material_id)
                    nuevo_precio = float(valor)
                    
                    # Solo guardamos si el precio realmente cambió para ahorrar recursos
                    if material.precio_costo != nuevo_precio:
                        material.precio_costo = nuevo_precio
                        material.modificado_por = request.user
                        material.save()
                except (Material.DoesNotExist, ValueError):
                    continue # Si hay un error con un material, lo salta y sigue con el resto
                    
        messages.success(request, 'Los precios de los materiales han sido actualizados.')
        return redirect('inventario_print')

    # Si es GET, mostramos la lista de materiales
    materiales = Material.objects.filter(activo=True).order_by('nombre')
    return render(request, 'gestionar_precios.html', {'materiales': materiales, 'rol': 'Jefe'})

@user_passes_test(es_jefe)
def cancelar_orden(request, orden_id):
    if request.method == 'POST':
        orden = get_object_or_404(Orden, id=orden_id)
        orden.estatus = 'CANCELADO'
        orden.save()
        messages.warning(request, f'La Orden #{orden.id} ha sido cancelada. Ya no aparecerá en el taller.')
        orden.modificado_por = request.user
    return redirect('historial_ordenes')

@user_passes_test(es_jefe)
def eliminar_producto(request, producto_id):
    if request.method == 'POST':
        producto = get_object_or_404(Producto, id=producto_id)
        producto.activo = False
        producto.modificado_por = request.user
        producto.save()
        messages.info(request, f'El producto "{producto.nombre}" ha sido eliminado del catálogo.')
    return redirect('catalogo_productos')

@user_passes_test(es_jefe)
def eliminar_ingrediente(request, receta_id):
    if request.method == 'POST':
        # Buscamos el registro en la tabla intermedia 'Receta'
        ingrediente = get_object_or_404(Receta, id=receta_id)
        producto_id = ingrediente.producto.id # Guardamos el id para saber a dónde regresar
        
        # Soft delete: lo desactivamos en lugar de borrarlo
        ingrediente.activo = False
        ingrediente.save()
        
        messages.warning(request, f'Se quitó "{ingrediente.material.nombre}" de la receta.')
        return redirect('gestionar_receta', producto_id=producto_id)
        
    return redirect('catalogo_productos')

# --- VISTA PARA "BORRAR" (Solo Admin) ---
@user_passes_test(es_jefe)
def eliminar_producto(request, pk):
    # Buscamos el producto, si no existe da error 404
    producto = get_object_or_404(Producto, pk=pk)
    
    # NO lo borramos (delete), solo lo desactivamos
    producto.activo = False
    producto.save()
    
    messages.warning(request, f'El producto "{producto.nombre}" ha sido desactivado y ya no se podrá vender.')
    return redirect('catalogo_productos') # O a donde tengas tu lista de productos

@user_passes_test(es_almacen) # Solo Jefe y Almacen pueden actualizar el estado
def actualizar_estado_producto(request, pk):
    producto = get_object_or_404(Producto, pk=pk)
    
    if request.method == 'POST':
        nuevo_estado = request.POST.get('estado')
        producto.estado = nuevo_estado
        producto.save()
        return redirect('almacen')

@user_passes_test(es_almacen)
def inventario_print(request):
    # Traemos solo los materiales activos, ordenados alfabéticamente
    materiales = Material.objects.filter(activo=True).order_by('nombre')
    rol_actual = 'Jefe' if es_jefe(request.user) else 'Almacen'
    
    return render(request, 'inventario_print.html', {
        'materiales': materiales,
        'rol': rol_actual
    })

@user_passes_test(es_almacen)
def gestionar_receta(request, producto_id):
    producto = get_object_or_404(Producto, id=producto_id)
    rol_actual = 'Jefe' if es_jefe(request.user) else 'Almacen'
    
    # Lógica para agregar un material a la receta (SOLO JEFE)
    if request.method == 'POST' and rol_actual == 'Jefe':
        material_id = request.POST.get('material_id')
        cantidad = request.POST.get('cantidad_usada')
        
        if material_id and cantidad:
            material = get_object_or_404(Material, id=material_id)
            # Evitamos duplicados usando get_or_create
            Receta.objects.get_or_create(
                producto=producto,
                material=material,
                defaults={'cantidad_usada': cantidad}
            )
            messages.success(request, f'{material.nombre} agregado a la receta.')
            return redirect('gestionar_receta', producto_id=producto.id)

    # Calculamos cuánto cuesta fabricarlo hoy
    costo_sugerido = producto.calcular_costo_materiales()
    materiales_disponibles = Material.objects.filter(activo=True)
    
    return render(request, 'gestionar_receta.html', {
        'producto': producto,
        'receta': producto.receta.filter(activo=True),
        'materiales_disponibles': materiales_disponibles,
        'costo_sugerido': costo_sugerido,
        'rol': rol_actual
    })

@user_passes_test(es_almacen)
def llegadas_material_view(request):
    # Ya no le pasamos las alertas aquí, solo las entregas
    proximas_entregas = PedidoMaterial.objects.filter(recibido=False).order_by('fecha_esperada')
    rol_actual = 'Jefe' if es_jefe(request.user) else 'Almacen'
    
    return render(request, 'llegadas.html', {
        'proximas_entregas': proximas_entregas, 
        'rol': rol_actual
    })

@user_passes_test(es_almacen)
def alertas_material_view(request):
    # Como stock_disponible es una @property, no podemos usar filter() directamente en la BD.
    # Así que traemos los activos y los filtramos con Python usando la función que creaste en el modelo.
    materiales = Material.objects.filter(activo=True)
    alertas = [m for m in materiales if m.esta_bajo_minimo()]
    
    rol_actual = 'Jefe' if es_jefe(request.user) else 'Almacen'
    return render(request, 'alertas_inventario.html', {'alertas': alertas, 'rol': rol_actual})

@user_passes_test(es_almacen)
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
        
        orden.modificado_por = request.user # Para logs de quién hizo el cambio
            
        orden.save()
        
    return redirect('lista_ordenes')

@user_passes_test(es_almacen)
def retroceder_estatus_orden(request, orden_id):
    if request.method == 'POST':
        orden = get_object_or_404(Orden, id=orden_id)
        
        # Máquina de estados en reversa
        if orden.estatus == 'ENTREGADO':
            orden.estatus = 'TERMINADO'
            messages.warning(request, f'Orden #{orden.id} regresó a TERMINADO.')
        elif orden.estatus == 'TERMINADO':
            orden.estatus = 'PRODUCCION'
            messages.warning(request, f'Orden #{orden.id} regresó a PRODUCCIÓN.')
        elif orden.estatus == 'PRODUCCION':
            orden.estatus = 'PENDIENTE'
            messages.warning(request, f'Orden #{orden.id} regresó a PENDIENTE.')

        orden.modificado_por = request.user
            
        orden.save()
        
    return redirect('lista_ordenes')


@user_passes_test(es_almacen)
def recibir_pedido_material(request, pedido_id):
    if request.method == 'POST':
        pedido = get_object_or_404(PedidoMaterial, id=pedido_id)
        
        if not pedido.recibido:
            # Capturamos las notas de recepción del formulario
            notas_recepcion = request.POST.get('notas_recepcion', '').strip()
            
            if notas_recepcion:
                # Formateamos la nota para que se vea quién y cuándo la puso
                fecha_hoy = timezone.now().strftime("%d/%m/%Y")
                cabecera = f"\n--- NOTA DE RECEPCIÓN ({fecha_hoy} por {request.user.username}) ---\n"
                pedido.notas = (pedido.notas or "") + cabecera + notas_recepcion

            pedido.recibido = True
            pedido.modificado_por = request.user # Guardamos quién lo recibió
            pedido.save() # Esto dispara la suma de stock automática en el modelo
            
            messages.success(request, f'Se recibió el material del Folio #{pedido.id}. Stock actualizado.')
        else:
            messages.info(request, 'Este pedido ya había sido recibido.')
            
    return redirect('llegadas_material')


@user_passes_test(es_almacen)
def historial_ordenes(request):
    ordenes = Orden.objects.filter(
        estatus__in=['ENTREGADO', 'CANCELADO'],
        activo=True
    ).order_by('-fecha_venta')
    
    # --- FILTROS DINÁMICOS ---
    folio = request.GET.get('folio')
    cliente = request.GET.get('cliente')
    estatus_filtro = request.GET.get('estatus')
    fecha_inicio = request.GET.get('fecha_inicio')
    fecha_fin = request.GET.get('fecha_fin')

    if folio:
        ordenes = ordenes.filter(id=folio)
    
    if cliente:
        ordenes = ordenes.filter(cliente__icontains=cliente)
        
    if estatus_filtro:
        ordenes = ordenes.filter(estatus=estatus_filtro)
        
    if fecha_inicio and fecha_fin:
        # Filtramos por rango de fecha (asumiendo que fecha_venta es DateTime)
        ordenes = ordenes.filter(fecha_venta__date__range=[fecha_inicio, fecha_fin])

    rol_actual = 'Jefe' if es_jefe(request.user) else 'Almacen'

    context = {
        'ordenes': ordenes,
        'opciones_estatus': ['ENTREGADO', 'CANCELADO'],
        'rol': rol_actual 
    }
    return render(request, 'historial_ordenes.html', context)

# --- MÓDULOS SEPARADOS ---

@user_passes_test(es_almacen)
def lista_ordenes_view(request):
    ordenes_activas = Orden.objects.exclude(
        estatus__in=['ENTREGADO', 'CANCELADO']
    ).filter(activo=True).order_by('fecha_venta')
    
    rol_actual = 'Jefe' if es_jefe(request.user) else 'Almacen'
    return render(request, 'ordenes.html', {'ordenes_activas': ordenes_activas, 'rol': rol_actual})

@user_passes_test(es_almacen)
def llegadas_material_view(request):
    alerta_stock = Material.objects.filter(stock_actual__lte=F('stock_minimo'))
    proximas_entregas = PedidoMaterial.objects.filter(recibido=False).order_by('fecha_esperada')
    
    rol_actual = 'Jefe' if es_jefe(request.user) else 'Almacen'
    return render(request, 'llegadas.html', {
        'alerta': alerta_stock, 
        'proximas_entregas': proximas_entregas, 
        'rol': rol_actual
    })

@user_passes_test(es_almacen)
def catalogo_productos_view(request):
    productos = Producto.objects.filter(activo=True)
    rol_actual = 'Jefe' if es_jefe(request.user) else 'Almacen'
    return render(request, 'catalogo.html', {'productos': productos, 'rol': rol_actual})

#Cambios 01/04/2026:
# historial de pedidos:
@user_passes_test(es_almacen)
def solicitar_material(request):
    """
    Formulario para que Jefe o Almacen registren un pedido a un proveedor.
    """
    if request.method == 'POST':
        material_id = request.POST.get('material')
        cantidad = request.POST.get('cantidad')
        proveedor = request.POST.get('proveedor')
        fecha = request.POST.get('fecha_esperada')
        notas = request.POST.get('notas', '')

        # Validación básica de campos obligatorios
        if material_id and cantidad and fecha:
            PedidoMaterial.objects.create(
                material_id=material_id,
                cantidad=cantidad,
                proveedor=proveedor,
                fecha_esperada=fecha,
                notas=notas,
                creado_por=request.user,# Para logs
                modificado_por=request.user#
            )
            messages.success(request, f"Se ha registrado el pedido de material correctamente.")
            return redirect('llegadas_material') # Redirige a la vista de llegadas pendientes
        else:
            messages.error(request, "Por favor, rellena los campos obligatorios (Material, Cantidad y Fecha).")

    rol_actual = 'Jefe' if es_jefe(request.user) else 'Almacen'
    # Si es GET, cargamos los materiales activos para el select del formulario
    materiales = Material.objects.filter(activo=True)
    return render(request, 'solicitar_material.html', {'materiales': materiales, 'rol': rol_actual})


@user_passes_test(es_almacen)
def historial_pedidos_material(request):
    """
    Muestra el historial de materiales que ya fueron recibidos en bodega.
    """
    # Filtramos solo los pedidos que ya fueron marcados como 'recibido' 
    pedidos = PedidoMaterial.objects.filter(
        recibido=True, 
        activo=True
    ).order_by('-fecha_modificacion') # Los más recientes primero
    
    # Filtros opcionales por proveedor desde la URL
    proveedor_query = request.GET.get('proveedor')
    if proveedor_query:
        pedidos = pedidos.filter(proveedor__icontains=proveedor_query)
        
    return render(request, 'historial_pedidos_material.html', {
        'pedidos': pedidos,
        'rol': 'Jefe' if es_jefe(request.user) else 'Almacen'
    })