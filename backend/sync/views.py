import json

from django.conf import settings
from django.core.exceptions import ValidationError, RequestDataTooBig
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET, require_POST

from .services import authenticate, normalize, snapshot, submit


def response(data,status=200):
    result=JsonResponse(data,status=status)
    result["Cache-Control"]="private, no-store"
    return result


def authorized(request):
    if not settings.DEBUG and not request.is_secure():
        return None
    return authenticate(request.headers.get("Authorization"))


@require_GET
def catalog(request):
    device=authorized(request)
    if device is None:
        return response({"error":"Acesso negado."},401)
    try:
        return response(snapshot(device))
    except ValidationError:
        return response({"error":"Acesso negado."},401)


@csrf_exempt  # Exclusivamente Bearer; cookies/sessão Django nunca autenticam esta rota.
@require_POST
def sale(request):
    device=authorized(request)
    if device is None:
        return response({"error":"Acesso negado."},401)
    if request.content_type != "application/json":
        return response({"error":"Use application/json."},415)
    try:
        if int(request.META.get("CONTENT_LENGTH") or 0)>32768:
            return response({"error":"Requisição muito grande."},413)
        body=request.body
        if len(body)>32768:
            return response({"error":"Requisição muito grande."},413)
        payload=normalize(json.loads(body))
    except RequestDataTooBig:
        return response({"error":"Requisição muito grande."},413)
    except (ValueError, UnicodeError, ValidationError, RecursionError):
        return response({"error":"Formato de venda inválido."},400)
    try:
        order=submit(device,payload)
    except ValidationError as exc:
        return response({"error":"; ".join(exc.messages)},409)
    return response({"id":payload["id"],"order_id":str(order.pk),"accepted":True})
