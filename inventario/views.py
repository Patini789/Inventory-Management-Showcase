# inventario/views.py
from django.shortcuts import redirect, get_object_or_404, render
from inventario.models import Material, Orden, Producto, Iconos, PedidoMaterial, Receta, DetalleOrden
from django.db import transaction
from django.contrib.auth.decorators import user_passes_test
from django.contrib import messages
from django.utils import timezone
from django.db.models import Q
from django.views.decorators.http import require_POST
from decimal import Decimal, InvalidOperation
import calendar
from inventario.models import PrestamoMaterial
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
    return user.is_superuser or user.groups.filter(name='Jefe').exists() or user.groups.filter(name='Vendedoras').exists()

def puede_ver_taller(user):
    return es_jefe(user) or user.groups.filter(name='Almacen').exists() or user.groups.filter(name='Vendedoras').exists()


def parse_decimal(value):
    try:
        amount = Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError):
        return None
    return amount if amount.is_finite() else None


def parse_positive_decimal(value):
    amount = parse_decimal(value)
    return amount if amount is not None and amount > 0 else None


def parse_non_negative_decimal(value):
    amount = parse_decimal(value)
    return amount if amount is not None and amount >= 0 else None


def locked_materials(material_ids):
    return {
        material.id: material
        for material in Material.objects.select_for_update().filter(id__in=material_ids).order_by('id')
    }

@user_passes_test(es_jefe)
def crear_producto(request):
    if request.method == 'POST':
        nombre = request.POST.get('nombre')
        descripcion = request.POST.get('descripcion', '')
        precio_menudeo = request.POST.get('precio_menudeo', 0)
        precio_mayoreo = request.POST.get('precio_mayoreo', 0)
        try:
            stock = int(request.POST.get('stock_exhibicion', 0))
        except (TypeError, ValueError):
            stock = None
        icono_id = request.POST.get('icono_representativo')
        
        if nombre and precio_menudeo and stock is not None and stock >= 0:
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
            messages.error(request, 'El nombre, el precio de menudeo y un stock no negativo son obligatorios.')
    rol_actual = 'Jefe' if es_jefe(request.user) else 'Almacen'
    iconos = Iconos.objects.filter(activo=True)
    return render(request, 'crear_producto.html', {'iconos': iconos, 'rol': rol_actual})

@user_passes_test(es_jefe)
def agregar_material(request):
    if request.method == 'POST':
        nombre = request.POST.get('nombre')
        unidad = request.POST.get('unidad_medida')
        precio_costo = parse_non_negative_decimal(request.POST.get('precio_costo'))
        stock_minimo = parse_non_negative_decimal(request.POST.get('stock_minimo', 5))
        stock_inicial = parse_non_negative_decimal(request.POST.get('stock_inicial', 0))

        if nombre and precio_costo is not None and stock_minimo is not None and stock_inicial is not None:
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
        messages.error(request, 'Ingresa valores válidos y no negativos para el material.')

    rol_actual = 'Jefe' if es_jefe(request.user) else 'Almacen'
    return render(request, 'agregar_material.html', {'unidades': Material.UNIDAD_CHOICES, 'rol': rol_actual})

# ==========================================
# AJUSTAR INVENTARIO FÍSICO (Solo Jefe)
# ==========================================
# ==========================================
# AJUSTAR INVENTARIO FÍSICO (Solo Jefe)
# ==========================================
@user_passes_test(es_jefe)
def actualizar_stock_material(request, material_id):
    if request.method == 'POST':
        nuevo_stock = parse_non_negative_decimal(request.POST.get('nuevo_stock'))

        if nuevo_stock is None:
            messages.error(request, 'El valor ingresado no es válido y debe ser no negativo.')
            return redirect('inventario_print')

        limite_maximo = Decimal('9999999999.99')
        if nuevo_stock > limite_maximo:
            messages.error(request, 'El número ingresado es demasiado grande y supera el límite de capacidad del sistema.')
            return redirect('inventario_print')

        with transaction.atomic():
            material = get_object_or_404(
                Material.objects.select_for_update(),
                id=material_id,
            )
            material.stock_actual = nuevo_stock
            material.modificado_por = request.user
            material.save()
        messages.success(request, f'El stock de "{material.nombre}" fue ajustado a {nuevo_stock} {material.unidad_medida}.')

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
# ==========================================
# ACTUALIZAR PRECIOS DEL PRODUCTO (Solo Jefe)
# ==========================================
@user_passes_test(es_jefe)
def actualizar_precios_producto(request, producto_id):
    if request.method == 'POST':
        producto = get_object_or_404(Producto, id=producto_id)
        try:
            nuevo_menudeo = float(request.POST.get('precio_menudeo'))
            nuevo_mayoreo = float(request.POST.get('precio_mayoreo'))
            
            # Verificamos si realmente cambiaron para no hacer queries innecesarios
            if producto.precio_menudeo != nuevo_menudeo or producto.precio_mayoreo != nuevo_mayoreo:
                producto.precio_menudeo = nuevo_menudeo
                producto.precio_mayoreo = nuevo_mayoreo
                producto.modificado_por = request.user # Guardamos en la auditoría
                producto.save()
                messages.success(request, f'Los precios de "{producto.nombre}" fueron actualizados.')
            else:
                messages.info(request, 'No se hicieron cambios en los precios.')
        except (ValueError, TypeError):
            messages.error(request, 'Por favor, ingresa valores numéricos válidos.')
            
    return redirect('gestionar_receta', producto_id=producto_id)

@user_passes_test(es_jefe)
def cancelar_orden(request, orden_id):
    if request.method == 'POST':
        with transaction.atomic():
            orden = get_object_or_404(
                Orden.objects.select_for_update(),
                id=orden_id,
            )
            accion = request.POST.get('accion_cancelacion') # 'recuperar_material' o 'mandar_exhibicion'
            detalles = list(orden.detalles.filter(activo=True).select_related('producto'))

            # Si la orden ya estaba en Almacén (TERMINADO), ya se descontó el material físico
            if orden.estatus == 'TERMINADO':
                if accion == 'recuperar_material':
                    recetas = [
                        item
                        for detalle in detalles
                        for item in detalle.producto.receta.filter(activo=True)
                    ]
                    materiales = locked_materials({item.material_id for item in recetas})
                    for detalle in detalles:
                        for item in detalle.producto.receta.filter(activo=True):
                            material = materiales[item.material_id]
                            material.stock_actual += item.cantidad_usada * detalle.cantidad
                            material.save()
                    messages.success(request, f"Orden #{orden.id} cancelada. Materiales devueltos al inventario.")

                elif accion == 'mandar_exhibicion':
                    productos = {
                        producto.id: producto
                        for producto in Producto.objects.select_for_update().filter(
                            id__in={detalle.producto_id for detalle in detalles}
                        ).order_by('id')
                    }
                    for detalle in detalles:
                        producto = productos[detalle.producto_id]
                        producto.stock_exhibicion += detalle.cantidad
                        producto.save()
                    messages.success(request, f"Orden #{orden.id} cancelada. Carritos movidos a Exhibición.")
            else:
                messages.warning(request, f"Orden #{orden.id} cancelada. No se requirieron ajustes de material.")
            orden.estatus = 'CANCELADO'
            orden.modificado_por = request.user
            orden.save()
    return redirect('lista_ordenes')

@user_passes_test(es_jefe)
@require_POST
def eliminar_producto(request, pk):
    producto = get_object_or_404(Producto, pk=pk)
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
        cantidad = parse_positive_decimal(request.POST.get('cantidad_usada'))
        
        if material_id and cantidad is not None:
            material = get_object_or_404(Material, id=material_id)
            
            # SOLUCIÓN AL BUG: Usamos update_or_create y forzamos activo=True
            ingrediente, creado = Receta.objects.update_or_create(
                producto=producto,
                material=material,
                defaults={
                    'cantidad_usada': cantidad,
                    'activo': True,  # ¡Revivimos el registro si estaba oculto!
                    'modificado_por': request.user
                }
            )
            
            # Si es totalmente nuevo, le registramos quién lo creó
            if creado:
                ingrediente.creado_por = request.user
                ingrediente.save()

            messages.success(request, f'{material.nombre} agregado a la receta.')
            return redirect('gestionar_receta', producto_id=producto.id)
        messages.error(request, 'La cantidad del material debe ser mayor que cero.')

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
def alertas_material_view(request):
    # Como stock_disponible es una @property, no podemos usar filter() directamente en la BD.
    # Así que traemos los activos y los filtramos con Python usando la función que creaste en el modelo.
    materiales = Material.objects.filter(activo=True)
    alertas = [m for m in materiales if m.esta_bajo_minimo()]
    
    rol_actual = 'Jefe' if es_jefe(request.user) else 'Almacen'
    return render(request, 'alertas_inventario.html', {'alertas': alertas, 'rol': rol_actual})

@user_passes_test(es_almacen)
def producir_para_stock(request):
    if request.method == 'POST':
        producto_id = request.POST.get('producto_id')
        try:
            cantidad = int(request.POST.get('cantidad', 0))
        except (TypeError, ValueError):
            messages.error(request, 'La cantidad debe ser un entero válido.')
            return redirect('producir_para_stock')

        if not producto_id or cantidad <= 0:
            messages.error(request, 'La cantidad a fabricar debe ser mayor que cero.')
            return redirect('producir_para_stock')

        with transaction.atomic():
            producto = get_object_or_404(
                Producto.objects.select_for_update(),
                id=producto_id,
                activo=True,
            )
            recetas = list(producto.receta.filter(activo=True).select_related('material'))
            materiales = locked_materials({item.material_id for item in recetas})

            materiales_faltantes = []
            for item in recetas:
                material = materiales[item.material_id]
                necesitamos = item.cantidad_usada * cantidad
                if material.stock_disponible < necesitamos:
                    faltante = necesitamos - material.stock_disponible
                    materiales_faltantes.append(f"{faltante} {material.get_unidad_medida_display()} de {material.nombre}")

            if materiales_faltantes:
                mensajes = ", ".join(materiales_faltantes)
                messages.error(request, f'No hay suficiente material libre en inventario. Faltan: {mensajes}')
                return redirect('producir_para_stock')

            for item in recetas:
                material = materiales[item.material_id]
                material.stock_actual -= item.cantidad_usada * cantidad
                material.save()

            producto.stock_exhibicion += cantidad
            producto.modificado_por = request.user
            producto.save()

            messages.success(request, f"Se fabricaron {cantidad} {producto.nombre}. Materiales descontados del inventario.")
            return redirect('catalogo_productos')
            
    productos = Producto.objects.filter(activo=True).order_by('nombre')
    return render(request, 'producir_stock.html', {'productos': productos})

# ==========================================
# AVANZAR ESTATUS Y DESCONTAR MATERIAL
# ==========================================
@user_passes_test(es_almacen)
def avanzar_estatus_orden(request, orden_id):
    if request.method == 'POST':
        with transaction.atomic():
            orden = get_object_or_404(
                Orden.objects.select_for_update(),
                id=orden_id,
            )

            if orden.estatus == 'PENDIENTE':
                orden.estatus = 'PRODUCCION'
                messages.success(request, f'Orden #{orden.id} iniciada en producción (Empacado).')

            elif orden.estatus == 'PRODUCCION':
                detalles = list(orden.detalles.filter(activo=True).select_related('producto'))
                recetas = [
                    item
                    for detalle in detalles
                    for item in detalle.producto.receta.filter(activo=True).select_related('material')
                ]
                materiales = locked_materials({item.material_id for item in recetas})

                materiales_faltantes = []
                for detalle in detalles:
                    for item_receta in detalle.producto.receta.filter(activo=True).select_related('material'):
                        material = materiales[item_receta.material_id]
                        cantidad_gastada = item_receta.cantidad_usada * detalle.cantidad
                        if material.stock_actual < cantidad_gastada:
                            faltante = cantidad_gastada - material.stock_actual
                            materiales_faltantes.append(f"{faltante} {material.get_unidad_medida_display()} de {material.nombre}")

                if materiales_faltantes:
                    mensajes = ", ".join(materiales_faltantes)
                    messages.error(request, f'No se puede mandar a Almacén. Falta material físico para armar esta orden: {mensajes}')
                    return redirect('lista_ordenes')

                for detalle in detalles:
                    for item_receta in detalle.producto.receta.filter(activo=True):
                        material = materiales[item_receta.material_id]
                        material.stock_actual -= item_receta.cantidad_usada * detalle.cantidad
                        material.save()

                orden.estatus = 'TERMINADO'
                messages.success(request, f'Orden #{orden.id} enviada a Almacén. Materiales descontados del inventario físico.')

            elif orden.estatus == 'TERMINADO':
                orden.estatus = 'ENTREGADO'
                messages.success(request, f'Orden #{orden.id} marcada como entregada al cliente.')

            orden.modificado_por = request.user
            orden.save()
        
    return redirect('lista_ordenes')

# ==========================================
# RETROCEDER ESTATUS Y DEVOLVER MATERIAL
# ==========================================
@user_passes_test(es_almacen)
def retroceder_estatus_orden(request, orden_id):
    if request.method == 'POST':
        with transaction.atomic():
            orden = get_object_or_404(
                Orden.objects.select_for_update(),
                id=orden_id,
            )

            if orden.estatus == 'ENTREGADO':
                orden.estatus = 'TERMINADO'
                messages.warning(request, f'Orden #{orden.id} regresó a "En Almacén".')

            elif orden.estatus == 'TERMINADO':
                detalles = list(orden.detalles.filter(activo=True).select_related('producto'))
                recetas = [
                    item
                    for detalle in detalles
                    for item in detalle.producto.receta.filter(activo=True)
                ]
                materiales = locked_materials({item.material_id for item in recetas})
                orden.estatus = 'PRODUCCION'

                for detalle in detalles:
                    for item_receta in detalle.producto.receta.filter(activo=True):
                        material = materiales[item_receta.material_id]
                        material.stock_actual += item_receta.cantidad_usada * detalle.cantidad
                        material.save()

                messages.warning(request, f'Orden #{orden.id} regresó a "Empacado". Los materiales volvieron al inventario.')

            elif orden.estatus == 'PRODUCCION':
                orden.estatus = 'PENDIENTE'
                messages.warning(request, f'Orden #{orden.id} regresó a "Ensamble".')

            orden.modificado_por = request.user
            orden.save()
        
    return redirect('lista_ordenes')

@user_passes_test(es_almacen)
def recibir_pedido_material(request, pedido_id):
    if request.method == 'POST':
        with transaction.atomic():
            pedido = get_object_or_404(
                PedidoMaterial.objects.select_for_update(),
                id=pedido_id,
            )
            material = get_object_or_404(
                Material.objects.select_for_update(),
                id=pedido.material_id,
            )
            pedido.material = material

            if not pedido.recibido:
                if pedido.estatus != 'APROBADO':
                    messages.error(request, 'Solo se pueden recibir pedidos aprobados.')
                    return redirect('llegadas_material')

                limite_maximo = Decimal('9999999999.99')
                nuevo_total = material.stock_actual + pedido.cantidad

                if nuevo_total > limite_maximo:
                    messages.error(request, f'¡Alto! No puedes recibir esto. El stock de "{material.nombre}" superaría el límite de la base de datos. Por favor, ajusta el inventario.')
                    return redirect('llegadas_material')

                notas_recepcion = request.POST.get('notas_recepcion', '').strip()

                if notas_recepcion:
                    fecha_hoy = timezone.now().strftime("%d/%m/%Y")
                    cabecera = f"\n--- NOTA DE RECEPCIÓN ({fecha_hoy} por {request.user.username}) ---\n"
                    pedido.notas = (pedido.notas or "") + cabecera + notas_recepcion

                pedido.recibido = True
                pedido.modificado_por = request.user
                pedido.save()

                messages.success(request, f'Se recibió el material del Folio OC-{pedido.id}. Stock actualizado.')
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

    if not request.GET:
        hoy = timezone.now().date()
        fecha_inicio = hoy.replace(day=1).strftime('%Y-%m-%d')
        ultimo_dia = calendar.monthrange(hoy.year, hoy.month)[1]
        fecha_fin = hoy.replace(day=ultimo_dia).strftime('%Y-%m-%d')

    # Aplicamos los filtros
    if folio:
        if folio.isdigit():
            ordenes = ordenes.filter(Q(id=folio) | Q(folio_cliente__icontains=folio))
        else:
            ordenes = ordenes.filter(folio_cliente__icontains=folio)
    
    if cliente:
        ordenes = ordenes.filter(cliente__icontains=cliente)
        
    if estatus_filtro:
        ordenes = ordenes.filter(estatus=estatus_filtro)
        
    if fecha_inicio and fecha_fin and not folio:
        ordenes = ordenes.filter(fecha_venta__date__range=[fecha_inicio, fecha_fin])

    rol_actual = 'Jefe' if es_jefe(request.user) else 'Almacen'

    # --- CALCULAR TOTAL VENDIDO ---
    total_dinero = 0
    if rol_actual == 'Jefe':
        total_dinero = sum(o.total_con_iva for o in ordenes if o.estatus == 'ENTREGADO')

    context = {
        'ordenes': ordenes,
        'opciones_estatus': ['ENTREGADO', 'CANCELADO'],
        'rol': rol_actual,
        'total_dinero': total_dinero,
        'folio_query': folio,
        'cliente_query': cliente,
        'fecha_inicio': fecha_inicio,
        'fecha_fin': fecha_fin
    }
    return render(request, 'historial_ordenes.html', context)

@user_passes_test(es_almacen)
def catalogo_productos_view(request):
    productos = Producto.objects.filter(activo=True)
    rol_actual = 'Jefe' if es_jefe(request.user) else 'Almacen'
    return render(request, 'catalogo.html', {'productos': productos, 'rol': rol_actual})

#Cambios 01/04/2026:
# historial de pedidos:
# ==========================================
# SOLICITAR MATERIAL Y AUTO-APROBACIÓN
# ==========================================
@user_passes_test(es_almacen)
def solicitar_material(request):
    if request.method == 'POST':
        material_id = request.POST.get('material')
        cantidad = request.POST.get('cantidad')
        proveedor = request.POST.get('proveedor')
        folio_proveedor = request.POST.get('folio_proveedor')
        fecha = request.POST.get('fecha_esperada')
        notas = request.POST.get('notas', '')
        cantidad = parse_positive_decimal(request.POST.get('cantidad'))

        if material_id and cantidad is not None and fecha:
            # LÓGICA DE APROBACIÓN: Si es jefe, se aprueba solo. Si es almacén, se va a revisión.
            es_jefe_actual = es_jefe(request.user)
            estatus_pedido = 'APROBADO' if es_jefe_actual else 'PENDIENTE'

            nuevo_pedido = PedidoMaterial.objects.create(
                material_id=material_id,
                cantidad=cantidad,
                proveedor=proveedor,
                folio_proveedor=folio_proveedor,
                fecha_esperada=fecha,
                notas=notas,
                estatus=estatus_pedido, # Asignamos el estatus
                creado_por=request.user,
                modificado_por=request.user
            )
            
            if es_jefe_actual:
                messages.success(request, f"Material solicitado correctamente (Folio #{nuevo_pedido.id}).")
            else:
                messages.info(request, f"Solicitud #{nuevo_pedido.id} enviada al Jefe para su aprobación.")
            
            # REDIRECCIÓN: Lo mandamos a la MISMA página para que siga pidiendo
            return redirect('solicitar_material')
        else:
            messages.error(request, "La cantidad debe ser mayor que cero y los campos obligatorios deben estar completos.")

    materiales = Material.objects.filter(activo=True)
    rol_actual = 'Jefe' if es_jefe(request.user) else 'Almacen'
    return render(request, 'solicitar_material.html', {'materiales': materiales, 'rol': rol_actual})


# ==========================================
# APROBAR / RECHAZAR PEDIDOS (Solo Jefe)
# ==========================================
@user_passes_test(es_jefe)
def aprobar_pedido(request, pedido_id):
    if request.method == 'POST':
        pedido = get_object_or_404(PedidoMaterial, id=pedido_id)
        pedido.estatus = 'APROBADO'
        pedido.modificado_por = request.user
        pedido.save()
        messages.success(request, f'Orden de Compra #{pedido.id} aprobada.')
    return redirect('llegadas_material')

@user_passes_test(es_jefe)
def rechazar_pedido(request, pedido_id):
    if request.method == 'POST':
        pedido = get_object_or_404(PedidoMaterial, id=pedido_id)
        pedido.estatus = 'RECHAZADO'
        pedido.modificado_por = request.user
        pedido.save()
        messages.warning(request, f'Orden de Compra #{pedido.id} rechazada.')
    return redirect('llegadas_material')

# ==========================================
# ACTUALIZAR VISTA DE LLEGADAS
# ==========================================
@user_passes_test(es_almacen)
def llegadas_material_view(request):
    # SOLO mostramos las que están aprobadas y no se han recibido
    proximas_entregas = PedidoMaterial.objects.filter(
        recibido=False, estatus='APROBADO', activo=True
    ).order_by('fecha_esperada')
    
    # Buscamos las pendientes para mostrárselas al Jefe
    pedidos_pendientes = PedidoMaterial.objects.filter(
        estatus='PENDIENTE', activo=True
    ).order_by('fecha_creacion')
    
    rol_actual = 'Jefe' if es_jefe(request.user) else 'Almacen'
    
    return render(request, 'llegadas.html', {
        'proximas_entregas': proximas_entregas, 
        'pedidos_pendientes': pedidos_pendientes, # Enviamos las pendientes al HTML
        'rol': rol_actual
    })


@user_passes_test(es_almacen)
def historial_pedidos_material(request):
    """
    Muestra el historial de materiales que ya fueron recibidos en bodega.
    """
    pedidos = PedidoMaterial.objects.filter(
        recibido=True, 
        activo=True
    ).order_by('-fecha_modificacion')
    
    # Recogemos los datos del buscador
    query = request.GET.get('q')
    fecha_inicio = request.GET.get('fecha_inicio')
    fecha_fin = request.GET.get('fecha_fin')

    # Filtro por texto (Folio del Taller, Folio del Proveedor o Nombre del Proveedor)
    if query:
        if query.isdigit():
            pedidos = pedidos.filter(
                Q(id=query) | 
                Q(folio_proveedor__icontains=query) | 
                Q(proveedor__icontains=query)
            )
        else:
            pedidos = pedidos.filter(
                Q(folio_proveedor__icontains=query) | 
                Q(proveedor__icontains=query)
            )
            
    # Filtro por fechas (basado en la fecha en que se recibió el material)
    if fecha_inicio and fecha_fin:
        pedidos = pedidos.filter(fecha_modificacion__date__range=[fecha_inicio, fecha_fin])
        
    return render(request, 'historial_pedidos_material.html', {
        'pedidos': pedidos,
        'rol': 'Jefe' if es_jefe(request.user) else 'Almacen',
        'query': query,
        'fecha_inicio': fecha_inicio,
        'fecha_fin': fecha_fin
    })
# ==========================================
# CREAR NUEVA VENTA (Vendedoras y Jefe)
# ==========================================
@user_passes_test(es_ventas)
def crear_venta(request):
    if request.method == 'POST':
        cliente = request.POST.get('cliente')
        folio_cliente = request.POST.get('folio_cliente')
        tipo_venta = request.POST.get('tipo_venta') or 'MENUDEO'
        notas = request.POST.get('notas', '')
        producto_id = request.POST.get('producto_id')
        try:
            cantidad = int(request.POST.get('cantidad', 1))
        except (TypeError, ValueError):
            messages.error(request, 'La cantidad debe ser un entero válido.')
            return redirect('crear_venta')

        if not cliente or not producto_id or cantidad <= 0:
            messages.error(request, 'La cantidad debe ser mayor que cero y los campos obligatorios deben estar completos.')
            return redirect('crear_venta')

        # Leemos si el switch de exhibición está activado ('on' es lo que manda HTML)
        tomar_exhibicion = request.POST.get('tomar_exhibicion') == 'on'

        with transaction.atomic():
            producto = get_object_or_404(
                Producto.objects.select_for_update(),
                id=producto_id,
                activo=True,
            )

            # --- RUTA 1: VENTA DE EXHIBICIÓN (Entrega inmediata) ---
            if tomar_exhibicion:
                if producto.stock_exhibicion < cantidad:
                    messages.error(request, f'No puedes vender {cantidad}. Solo hay {producto.stock_exhibicion} de "{producto.nombre}" en exhibición.')
                    return redirect('crear_venta')

                producto.stock_exhibicion -= cantidad
                producto.save()

                nueva_orden = Orden.objects.create(
                    vendedor=request.user,
                    cliente=cliente,
                    folio_cliente=folio_cliente,
                    tipo_venta=tipo_venta,
                    notas=notas,
                    estatus='ENTREGADO',
                    creado_por=request.user,
                    modificado_por=request.user
                )
                mensaje_exito = f'¡Venta directa registrada! Carrito entregado de exhibición. Folio #{nueva_orden.id}.'

            # --- RUTA 2: MANDAR AL TALLER (Bajo pedido) ---
            else:
                nueva_orden = Orden.objects.create(
                    vendedor=request.user,
                    cliente=cliente,
                    folio_cliente=folio_cliente,
                    tipo_venta=tipo_venta,
                    notas=notas,
                    estatus='PENDIENTE',
                    creado_por=request.user,
                    modificado_por=request.user
                )
                mensaje_exito = f'¡Venta registrada exitosamente! Mandada a Taller. Folio #{nueva_orden.id}.'

            DetalleOrden.objects.create(
                orden=nueva_orden,
                producto=producto,
                cantidad=cantidad,
                creado_por=request.user,
                modificado_por=request.user
            )

            messages.success(request, mensaje_exito)
            return redirect('home')

    productos = Producto.objects.filter(activo=True).order_by('nombre')
    rol_actual = 'Jefe' if es_jefe(request.user) else 'Vendedoras'
    return render(request, 'crear_venta.html', {'productos': productos, 'rol': rol_actual})

@user_passes_test(puede_ver_taller)
def lista_ordenes_view(request):
    ordenes_activas = Orden.objects.exclude(
        estatus__in=['ENTREGADO', 'CANCELADO']
    ).filter(activo=True).order_by('fecha_venta')
    
    query = request.GET.get('q')
    if query:
        if query.isdigit():
            ordenes_activas = ordenes_activas.filter(
                Q(id=query) | Q(folio_cliente__icontains=query) | Q(cliente__icontains=query)
            )
        else:
            ordenes_activas = ordenes_activas.filter(
                Q(folio_cliente__icontains=query) | Q(cliente__icontains=query)
            )

    # Identificamos el rol exacto para pasarlo al HTML
    if es_jefe(request.user):
        rol_actual = 'Jefe'
    elif request.user.groups.filter(name='Vendedoras').exists():
        rol_actual = 'Vendedoras'
    else:
        rol_actual = 'Almacen'

    return render(request, 'ordenes.html', {
        'ordenes_activas': ordenes_activas, 
        'rol': rol_actual,
        'query': query
    })


@user_passes_test(es_almacen)
def prestar_material(request):
    if request.method == 'POST':
        material_id = request.POST.get('material_id')

        cantidad = parse_positive_decimal(request.POST.get('cantidad'))
        if cantidad is None:
            messages.error(request, "La cantidad debe ser un número mayor que cero.")
            return redirect('prestar_material')

        with transaction.atomic():
            material = get_object_or_404(
                Material.objects.select_for_update(),
                id=material_id,
                activo=True,
            )

            if material.stock_actual < cantidad:
                messages.error(request, f"No hay suficiente material. Stock: {material.stock_actual}")
                return redirect('prestar_material')

            material.stock_actual -= cantidad
            material.modificado_por = request.user
            material.save()

            PrestamoMaterial.objects.create(
                material=material,
                cantidad=cantidad,
                entregado_a=request.POST.get('entregado_a'),
                proyecto=request.POST.get('proyecto'),
                creado_por=request.user,
                modificado_por=request.user
            )

            messages.success(request, f"Entrega registrada. Se descontaron {cantidad} de {material.nombre}.")
        return redirect('prestar_material')
    
    if es_jefe(request.user):
        rol_actual = 'Jefe'
    elif request.user.groups.filter(name='Vendedoras').exists():
        rol_actual = 'Vendedoras'
    else:
        rol_actual = 'Almacen'

    materiales = Material.objects.filter(activo=True).order_by('nombre')
    return render(request, 'prestar_material.html', {'materiales': materiales, 'rol': rol_actual})

@user_passes_test(es_almacen)
def historial_prestamos(request):
    prestamos = PrestamoMaterial.objects.filter(activo=True).order_by('-fecha_creacion')
    rol_actual = 'Jefe' if es_jefe(request.user) else 'Almacen'
    return render(request, 'historial_prestamos.html', {'prestamos': prestamos, 'rol': rol_actual})

