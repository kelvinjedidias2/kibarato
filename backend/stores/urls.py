from django.urls import path
from . import views

urlpatterns = [
    path("", views.dashboard, name="management-dashboard"),
    path("rede/<int:network_id>/nova-loja/", views.create_store, name="create-store"),
    path("loja/<slug:slug>/pedidos/", views.store_orders, name="store-orders"),
    path("loja/<slug:slug>/estoque/", views.inventory, name="store-inventory"),
    path("loja/<slug:slug>/funcionarios/", views.employees, name="store-employees"),
    path("loja/<slug:slug>/funcionarios/novo/", views.create_employee, name="create-employee"),
    path("loja/<slug:slug>/funcionarios/<int:membership_id>/", views.edit_employee, name="edit-employee"),
    path("loja/<slug:slug>/ofertas/nova/", views.create_offer, name="create-offer"),
    path("loja/<slug:slug>/ofertas/<int:offer_id>/editar/", views.edit_offer, name="edit-offer"),
    path("loja/<slug:slug>/ofertas/<int:offer_id>/movimentar/", views.adjust_stock, name="adjust-stock"),
    path("loja/<slug:slug>/ofertas/<int:offer_id>/historico/", views.movement_history, name="movement-history"),
]
