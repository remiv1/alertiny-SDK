"""Client HTTP pour les notifications Alertiny."""

from __future__ import annotations

import json
import math
from dataclasses import asdict
from typing import Any, Mapping, cast
from urllib.error import HTTPError
from urllib.parse import quote, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from .models import MailRequest

MAIL_PATH = "/api/v1/mails/"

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
        return [_redact(item, token) for item in cast(list[Any], value)]
    if isinstance(value, dict):
        return {
            _redact(key, token): _redact(item, token)
            for key, item in cast(dict[Any, Any], value).items()
        }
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

    def _request(
        self, method: str, path: str, payload: Mapping[str, Any] | None = None,
        *, authenticated: bool = True,
    ) -> Any:
        data = json.dumps(payload).encode("utf-8") if payload is not None else None
        headers = {"Accept": "application/json"}
        if authenticated:
            headers["Authorization"] = f"Bearer {self._token}"
        if data is not None:
            headers["Content-Type"] = "application/json"
        request = Request(self._base_url + path, data=data,
                          headers=headers, method=method)
        try:
            with self._opener.open(request, timeout=self._timeout) as response:
                return json.loads(response.read())
        except HTTPError as error:
            try:
                body = json.loads(error.read())
                detail = cast(
                    dict[str, Any],
                    body
                ).get("detail", body) if isinstance(body, dict) else body
            except ValueError:
                detail = None
            raise AlertinyHTTPError(error.code, _redact(detail, self._token)) from None
        except (OSError, ValueError):
            raise AlertinyNetworkError("Alertiny request failed or returned invalid JSON") from None

    def create_mail(self, payload: Mapping[str, Any] | MailRequest) -> dict[str, Any]:
        """Crée un brouillon et retourne son identifiant, son sujet et son HTML."""
        return self._request(
            "POST",
            MAIL_PATH,
            asdict(payload) if isinstance(payload, MailRequest) else payload,
        )

    def send_mail(self, payload: Mapping[str, Any] | MailRequest) -> dict[str, Any]:
        """Met directement une notification en file pour son envoi automatique."""
        return self._request(
            "POST",
            "/api/v1/mails/send",
            asdict(payload) if isinstance(payload, MailRequest) else payload,
        )

    def list_mails(self) -> dict[str, Any]:
        """Retourne les statuts publics des notifications."""
        return self._request("GET", MAIL_PATH)

    def get_mail(self, mail_id: str) -> dict[str, Any]:
        """Retourne le statut public d'une notification."""
        return self._request("GET", MAIL_PATH + quote(mail_id, safe=""))

    def retry_mail(self, mail_id: str) -> dict[str, Any]:
        """Remet en file une notification en échec."""
        return self._request("POST", MAIL_PATH + quote(mail_id, safe="") + "/retry")

    def process_mail(self, mail_id: str) -> dict[str, Any]:
        """Confirme un brouillon et déclenche une tentative immédiate de livraison."""
        return self._request("PUT", "/api/v1/mails/send/" + quote(mail_id, safe=""))

    def get_config(self) -> dict[str, Any]:
        """Retourne les paramètres mail exposés par l'API."""
        return self._request("GET", "/api/v1/config")

    def list_templates(self) -> list[dict[str, Any]]:
        """Retourne la liste des templates configurés."""
        return self._request("GET", "/api/v1/config/templates")

    def get_template(self, name: str) -> dict[str, Any]:
        """Retourne un template configuré par son nom."""
        return self._request("GET", "/api/v1/config/templates/" + quote(name, safe=""))

    def get_health(self) -> dict[str, Any]:
        """Retourne le diagnostic public de l'application."""
        return self._request("GET", "/health", authenticated=False)
