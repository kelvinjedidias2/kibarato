from django.urls import path
from . import views

urlpatterns = [
    path("loja/<slug:slug>/",views.overview,name="fiscal-overview"),
    path("loja/<slug:slug>/identidade/",views.identity,name="fiscal-identity"),
    path("loja/<slug:slug>/regime/",views.regime,name="fiscal-regime"),
    path("loja/<slug:slug>/produto/<int:offer_id>/classificar/",views.classification,name="fiscal-classify"),
    path("loja/<slug:slug>/produto/<int:offer_id>/simular/",views.simulation,name="fiscal-simulate"),
    path("loja/<slug:slug>/inventario/",views.inventory,name="fiscal-inventory"),
    path("loja/<slug:slug>/inventario/<int:snapshot_id>.csv",views.inventory_csv,name="fiscal-inventory-csv"),
    path("loja/<slug:slug>/pedido/<uuid:order_id>/",views.order_context,name="fiscal-order"),
]
