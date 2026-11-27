"""Client HTTP pour les notifications Alertiny."""

from __future__ import annotations

import json
import math
from typing import Any, Mapping
from urllib.error import HTTPError
from urllib.parse import quote, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener


class AlertinyError(Exception):
    """Erreur du client Alertiny."""


class AlertinyHTTPError(AlertinyError):
    """Erreur HTTP avec son statut et les détails renvoyés par l'API."""

    def __init__(self, status: int, detail: Any) -> None:
        super().__init__(f"Alertiny HTTP {status}")
        self.status = status
        self.detail = detail


class AlertinyNetworkError(AlertinyError):
    """Erreur de transport ou réponse JSON invalide."""


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req: Any, fp: Any, code: int, msg: str,
                         headers: Any, newurl: str) -> None:
        return None


def _redact(value: Any, token: str) -> Any:
    if isinstance(value, str):
        return value.replace(token, "[REDACTED]")
    if isinstance(value, list):
        return [_redact(item, token) for item in value]
    if isinstance(value, dict):
        return {_redact(key, token): _redact(item, token) for key, item in value.items()}
    return value


class AlertinyClient:
    """Accède à l'API mail V1 sans nouvelles tentatives automatiques.

    Args:
        base_url: URL du serveur, éventuellement avec un préfixe de chemin.
        token: Jeton Bearer de l'API.
        timeout: Délai réseau en secondes.
    """

    def __init__(self, base_url: str, token: str, timeout: float = 30.0) -> None:
        parsed = urlsplit(base_url)
        if (parsed.scheme not in ("http", "https") or not parsed.hostname
                or parsed.username is not None or parsed.password is not None
                or parsed.query or parsed.fragment):
            raise ValueError("Invalid Alertiny base URL")
        if not token or "\r" in token or "\n" in token:
            raise ValueError("Invalid Bearer token")
        if not math.isfinite(timeout) or timeout <= 0:
            raise ValueError("Timeout must be positive")
        self._base_url = base_url.rstrip("/")
        self._token = token
        self._timeout = timeout
        self._opener = build_opener(_NoRedirect())

    def _request(self, method: str, path: str, payload: Mapping[str, Any] | None = None) -> Any:
        data = json.dumps(payload).encode("utf-8") if payload is not None else None
        headers = {"Authorization": f"Bearer {self._token}", "Accept": "application/json"}
        if data is not None:
            headers["Content-Type"] = "application/json"
        request = Request(self._base_url + "/api/v1/mails" + path, data=data,
                          headers=headers, method=method)
        try:
            with self._opener.open(request, timeout=self._timeout) as response:
                return json.loads(response.read())
        except HTTPError as error:
            try:
                body = json.loads(error.read())
                detail = body.get("detail", body) if isinstance(body, dict) else body
            except ValueError:
                detail = None
            raise AlertinyHTTPError(error.code, _redact(detail, self._token)) from None
        except (OSError, ValueError):
            raise AlertinyNetworkError("Alertiny request failed or returned invalid JSON") from None

    def create_mail(self, payload: Mapping[str, Any]) -> dict[str, Any]:
        """Met une notification en file et retourne son identifiant et son statut."""
        return self._request("POST", "/", payload)

    def list_mails(self) -> dict[str, Any]:
        """Retourne les statuts publics des notifications."""
        return self._request("GET", "/")

    def get_mail(self, mail_id: str) -> dict[str, Any]:
        """Retourne le statut public d'une notification."""
        return self._request("GET", "/" + quote(mail_id, safe=""))

    def retry_mail(self, mail_id: str) -> dict[str, Any]:
        """Remet en file une notification en échec."""
        return self._request("POST", "/" + quote(mail_id, safe="") + "/retry")

    def process_mail(self, mail_id: str) -> dict[str, Any]:
        """Déclenche une tentative immédiate de livraison."""
        return self._request("PUT", "/send/" + quote(mail_id, safe=""))