from django.urls import path
from . import views

urlpatterns = [
    path("", views.dashboard, name="management-dashboard"),
    path("rede/<int:network_id>/nova-loja/", views.create_store, name="create-store"),
    path("loja/<slug:slug>/estoque/", views.inventory, name="store-inventory"),
]
