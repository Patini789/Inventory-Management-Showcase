import django
from django.shortcuts import render
from inventario.models import Material, Producto
from django.db.models import F

# Create your views here.
def dasboard_inventario(request):
    # Filtramos solo los materiales que están por debajo del mínimo definido
    alerta_stock = Material.objects.filter(stock_actual__lte=F('stock_minimo'))
    
    return render(request, 'core/dashboard.html', {
        'alertas': alerta_stock
    })

