from django.urls import path
from . import views

urlpatterns = [
    path("catalog/",views.catalog,name="sync-catalog"),
    path("sales/",views.sale,name="sync-sale"),
]
