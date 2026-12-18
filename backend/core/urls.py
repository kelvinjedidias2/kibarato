from django.urls import path
from .views import home, store_catalog

urlpatterns = [
    path("", home, name="home"),
    path("loja/<slug:slug>/", store_catalog, name="store-catalog"),
]
