from django.urls import path
from . import views

urlpatterns = [
    path("loja/<slug:slug>/", views.home, name="pos-home"),
    path("loja/<slug:slug>/caixa/<int:session_id>/vender/", views.sale, name="pos-sale"),
    path("loja/<slug:slug>/caixa/<int:session_id>/fechar/", views.close, name="pos-close"),
    path("loja/<slug:slug>/caixa/<int:session_id>/", views.session_detail, name="pos-session"),
    path("loja/<slug:slug>/recibo/<uuid:order_id>/", views.receipt, name="pos-receipt"),
]
