from django.urls import path
from . import views

urlpatterns = [
    path("loja/<slug:slug>/carrinho/", views.cart, name="cart"),
    path("loja/<slug:slug>/carrinho/<int:offer_id>/", views.set_quantity, name="set-quantity"),
    path("loja/<slug:slug>/carrinho/limpar/", views.clear_cart, name="clear-cart"),
    path("loja/<slug:slug>/finalizar/", views.finish, name="finish-order"),
    path("loja/<slug:slug>/recibo/", views.receipt, name="receipt"),
]
