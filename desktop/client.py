"""Transporte HTTP mínimo: TLS, Bearer em memória, sem seguir redirecionamentos."""
import json
import re
from urllib.parse import urlsplit
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.error import HTTPError, URLError


class SyncError(Exception):
    pass


class Conflict(SyncError):
    pass


def origin(value):
    try:
        parsed=urlsplit(value.strip())
        if (parsed.scheme not in ("https","http") or not parsed.hostname or parsed.username or parsed.password
                or parsed.path not in ("","/") or parsed.query or parsed.fragment):
            raise ValueError
        port=parsed.port
        if parsed.scheme=="http" and parsed.hostname not in ("127.0.0.1","localhost","::1"):
            raise ValueError
        host=parsed.hostname.lower()
        if ":" in host:
            host="["+host+"]"
        return f"{parsed.scheme}://{host}"+(f":{port}" if port is not None else "")
    except (ValueError,AttributeError) as exc:
        raise SyncError("Informe a origem HTTPS; HTTP somente em localhost para desenvolvimento.") from exc


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class API:
    def __init__(self, base, token):
        self.base=origin(base)
        if not re.fullmatch(r"[A-Za-z0-9_-]{43}",token or ""):
            raise SyncError("Token inválido.")
        self.token=token
        self.opener=build_opener(NoRedirect())

    def request(self, route, payload=None):
        body=json.dumps(payload).encode() if payload is not None else None
        req=Request(self.base+"/api/sync/v1/"+route, data=body,
                    headers={"Authorization":"Bearer "+self.token,"Content-Type":"application/json","Accept":"application/json"})
        try:
            with self.opener.open(req,timeout=8) as result:
                raw=result.read(16*1024*1024+1)
                if len(raw)>16*1024*1024:
                    raise SyncError("Resposta excede o limite.")
                return json.loads(raw)
        except HTTPError as exc:
            if exc.code==409:
                try:
                    error=json.loads(exc.read(32768)).get("error","Conflito no servidor.")
                    if not isinstance(error,str):
                        error="Conflito no servidor."
                except (ValueError,AttributeError):
                    error="Conflito no servidor."
                raise Conflict(error[:300]) from None
            raise SyncError(f"Servidor recusou a requisição (HTTP {exc.code}).") from None
        except (URLError,OSError,ValueError) as exc:
            raise SyncError("Sem resposta válida do servidor; os dados locais foram mantidos.") from None

    def catalog(self):
        return self.request("catalog/")

    def send(self,payload):
        return self.request("sales/",payload)
