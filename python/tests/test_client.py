"""Tests hors ligne du client Alertiny."""

from __future__ import annotations

import io
import json
from http.client import HTTPMessage
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request

import pytest

from alertiny_sdk import AlertinyClient, AlertinyHTTPError, AlertinyNetworkError


class FakeResponse:
    """Réponse factice pour les tests hors ligne."""
    def __enter__(self) -> FakeResponse:
        return self

    def __exit__(self, *_args: object) -> None:
        return None

    def read(self) -> bytes:
        """Retourne le corps de la réponse factice en bytes."""
        return b'{"id":"123","status":"pending"}'


@pytest.mark.parametrize("method,path,args,verb", [
    ("create_mail", "/api/v1/mails/", ({"sender": "a@example.com"},), "POST"),
    ("list_mails", "/api/v1/mails/", (), "GET"),
    ("get_mail", "/api/v1/mails/a%2Fb", ("a/b",), "GET"),
    ("retry_mail", "/api/v1/mails/a%2Fb/retry", ("a/b",), "POST"),
    ("process_mail", "/api/v1/mails/send/a%2Fb", ("a/b",), "PUT"),
])
def test_operations(
    monkeypatch: pytest.MonkeyPatch, method: str, path: str,
    args: tuple[Any, ...], verb: str,
) -> None:
    """Vérifie les méthodes, les chemins et les en-têtes des cinq opérations."""
    client = AlertinyClient("https://example.com", "secret-token", timeout=4)
    calls: list[tuple[Request, float]] = []

    def open_request(request: Request, timeout: float) -> FakeResponse:
        calls.append((request, timeout))
        return FakeResponse()

    monkeypatch.setattr(getattr(client, "_opener"), "open", open_request)
    result = getattr(client, method)(*args)
    request, timeout = calls[0]
    assert result["status"] == "pending"
    assert request.full_url == "https://example.com" + path
    assert request.get_method() == verb
    assert request.get_header("Authorization") == "Bearer secret-token"
    assert timeout == 4
    assert len(calls) == 1
    if method == "create_mail":
        assert isinstance(request.data, bytes)
        assert json.loads(request.data) == args[0]


@pytest.mark.parametrize("status", [301, 401, 404, 409, 422, 500, 503])
def test_http_errors_preserve_redacted_detail(monkeypatch: pytest.MonkeyPatch, status: int) -> None:
    """Conserve la structure des erreurs sans divulguer le jeton."""
    client = AlertinyClient("https://example.com", "secret-token")

    def fail(request: Request, timeout: float) -> None:
        raise HTTPError(request.full_url, status, "failure", HTTPMessage(), io.BytesIO(
            b'{"detail":[{"msg":"secret-token invalid"}]}'
        ))

    monkeypatch.setattr(getattr(client, "_opener"), "open", fail)
    with pytest.raises(AlertinyHTTPError) as caught:
        client.list_mails()
    assert caught.value.status == status
    assert caught.value.detail == [{"msg": "[REDACTED] invalid"}]
    assert "secret-token" not in str(caught.value)


@pytest.mark.parametrize("error", [URLError("secret-token"), TimeoutError("secret-token")])
def test_network_error_hides_token(monkeypatch: pytest.MonkeyPatch, error: Exception) -> None:
    """Masque les erreurs réseau et de délai sans nouvelle tentative."""
    client = AlertinyClient("https://example.com", "secret-token")
    calls: list[float] = []

    def fail(_request: Request, timeout: float) -> None:
        calls.append(timeout)
        raise error

    monkeypatch.setattr(getattr(client, "_opener"), "open", fail)
    with pytest.raises(AlertinyNetworkError) as caught:
        client.list_mails()
    assert "secret-token" not in str(caught.value)
    assert calls == [30.0]


def test_redirect_handler_rejects_redirects() -> None:
    """Vérifie qu'aucune redirection ne retransmet le jeton."""
    client = AlertinyClient("https://example.com", "secret-token")
    opener = getattr(client, "_opener")
    handler = next(item for item in opener.handlers if type(item).__name__ == "_NoRedirect")
    request = Request("https://example.com", headers={"Authorization": "Bearer secret-token"})
    assert handler.redirect_request(
        request,
        None,
        302,
        "Found",
        {},
        "https://other.example",
    ) is None

@pytest.mark.parametrize("url,token,timeout", [
    ("https://user:password@example.com", "token", 1),
    ("https://example.com?token=secret", "token", 1),
    ("https://example.com", "bad\ntoken", 1),
    ("https://example.com", "token", 0),
    ("https://example.com", "token", float("nan")),
])
def test_invalid_client_configuration(url: str, token: str, timeout: float) -> None:
    """Refuse les configurations de sécurité et de délai invalides."""
    with pytest.raises(ValueError):
        AlertinyClient(url, token, timeout)
