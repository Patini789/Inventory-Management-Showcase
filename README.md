# Inventory Management Showcase

![Django](https://img.shields.io/badge/Django-5.2-0c4b33?logo=django&logoColor=white)
![Python](https://img.shields.io/badge/Python-3.10%2B-3776ab?logo=python&logoColor=white)
![Database](https://img.shields.io/badge/Database-SQLite-003b57?logo=sqlite&logoColor=white)
![License](https://img.shields.io/badge/License-MIT-yellow.svg)

A role-based Django application for managing workshop inventory, product recipes, purchase requests and production orders.

All showcase records are fictional. The local SQLite database is ignored and can be rebuilt with the demo seed command.

<p align="center">
  <img src="docs/screenshots/01-dashboard-jefe.png" alt="Admin dashboard" width="100%">
</p>

## Highlights

- Role-based access for management, warehouse and sales.
- Material stock, minimum-stock alerts, loans and purchase receiving.
- Product recipes with calculated material costs and price tiers.
- Production workflow from pending order to delivery or cancellation.
- Audit fields and soft-delete behavior for operational records.

## Stack

- Python 3.10+
- Django 5.2
- SQLite for local development
- Bootstrap 5 and Bootstrap Icons via CDN

## Quick Setup

```bash
git clone https://github.com/Patini789/Inventory-Management-Showcase.git
cd Inventory-Management-Showcase
python -m venv .venv
```

```bash
# Windows PowerShell
.\.venv\Scripts\Activate.ps1

# macOS/Linux
source .venv/bin/activate
```

```bash
pip install -r requirements.txt
python manage.py migrate
python manage.py seed_demo --reset
python manage.py runserver
```

Open `http://127.0.0.1:8000/` after starting the server.

## Demo Access

`seed_demo` creates the following local accounts after migrations:

| Username | Role | Password |
| --- | --- | --- |
| `demo_jefe` | Full access | `showcase-demo-123` |
| `demo_almacen` | Warehouse | `showcase-demo-123` |
| `demo_ventas` | Sales | `showcase-demo-123` |

The seed also creates 4 materials, 2 products, 8 recipes, 4 orders, 3 purchase requests, 2 teams and 1 material loan. Use `--password` to choose another demo password.

```bash
python manage.py seed_demo --reset --password "your-demo-password"
```

`--reset` replaces local users and inventory records. Do not use it against production data.

## Screenshots

<table>
  <tr>
    <td><img src="docs/screenshots/02-catalogo.png" alt="Product catalog"></td>
    <td><img src="docs/screenshots/03-trabajos-terminados.png" alt="Completed work history"></td>
  </tr>
  <tr>
    <td><img src="docs/screenshots/04-receta-costeo.png" alt="Recipe and product costing"></td>
    <td><img src="docs/screenshots/05-ordenes-produccion.png" alt="Production orders"></td>
  </tr>
  <tr>
    <td><img src="docs/screenshots/06-inventario.png" alt="Inventory overview"></td>
    <td><img src="docs/screenshots/07-inventario-alertas.png" alt="Inventory alerts"></td>
  </tr>
  <tr>
    <td><img src="docs/screenshots/08-dashboard-ventas.png" alt="Sales dashboard"></td>
    <td><img src="docs/screenshots/09-roles-ventas.png" alt="Role-based sales order form"></td>
  </tr>
</table>

## Configuration

Copy `.env.example` as a reference and set `DJANGO_SECRET_KEY`, `DJANGO_DEBUG`, `DJANGO_ALLOWED_HOSTS` and `DJANGO_CSRF_TRUSTED_ORIGINS` through the environment when deploying. The project does not load `.env` automatically.

## Verification

```bash
python manage.py check
python manage.py test
```

No production database, uploaded media or customer information is included in the repository.

Released under the [MIT License](LICENSE).
