"""Controles conservadores para ambientes conectados; sem segredos em código."""
from django.core.exceptions import ImproperlyConfigured
from django.utils.cache import add_never_cache_headers


def validate_production(secret, hosts, db_password, sslmode):
    if len(secret)<50 or len(set(secret))<5 or secret.startswith(("django-insecure-","REPLACE_")):
        raise ImproperlyConfigured("DJANGO_SECRET_KEY de produção deve ser aleatória e ter pelo menos 50 caracteres.")
    if not hosts or any("*" in host or host.startswith(".") for host in hosts):
        raise ImproperlyConfigured("Defina DJANGO_ALLOWED_HOSTS com hosts explícitos, sem curingas.")
    if len(db_password)<16 or db_password.startswith("REPLACE_"):
        raise ImproperlyConfigured("POSTGRES_PASSWORD de produção deve ser forte e não usar o exemplo.")
    if sslmode!="verify-full":
        raise ImproperlyConfigured("Produção exige POSTGRES_SSLMODE=verify-full e CA confiável.")


class PrivateCacheMiddleware:
    """Impedir armazenamento em proxies e caches de dados de gestão e vendas."""
    def __init__(self,get_response):
        self.get_response=get_response

    def __call__(self,request):
        response=self.get_response(request)
        if request.path_info.startswith(("/gestao/","/accounts/","/admin/","/api/sync/","/loja/")):
            add_never_cache_headers(response)
        return response
