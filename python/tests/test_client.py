"""Tests hors ligne du client Alertiny."""

from __future__ import annotations

import io
import json
from http.client import HTTPMessage
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request

import pytest

from alertiny import AlertinyClient, AlertinyHTTPError, AlertinyNetworkError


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
    ("send_mail", "/api/v1/mails/send", ({"sender": "a@example.com"},), "POST"),
    ("get_config", "/api/v1/config", (), "GET"),
    ("list_templates", "/api/v1/config/templates", (), "GET"),
    ("get_template", "/api/v1/config/templates/a%2Fb", ("a/b",), "GET"),
    ("get_health", "/health", (), "GET"),
])
def test_operations(
    monkeypatch: pytest.MonkeyPatch, method: str, path: str,
    args: tuple[Any, ...], verb: str,
) -> None:
    """Vérifie les méthodes, les chemins et les en-têtes des cinq opérations."""
    client = AlertinyClient("https://example.com/prefix", "secret-token", timeout=4)
    calls: list[tuple[Request, float]] = []

    def open_request(request: Request, timeout: float) -> FakeResponse:
        calls.append((request, timeout))
        return FakeResponse()

    monkeypatch.setattr(getattr(client, "_opener"), "open", open_request)
    result = getattr(client, method)(*args)
    request, timeout = calls[0]
    assert result["status"] == "pending"
    assert request.full_url == "https://example.com/prefix" + path
    assert request.get_method() == verb
    assert request.get_header("Authorization") == (
        None if method == "get_health" else "Bearer secret-token"
    )
    assert timeout == 4
    assert len(calls) == 1
    if method in {"create_mail", "send_mail"}:
        assert isinstance(request.data, bytes)
        assert json.loads(request.data) == args[0]


def test_list_templates_returns_json_array(monkeypatch: pytest.MonkeyPatch) -> None:
    """Conserve la liste JSON retournée par la configuration des templates."""
    client = AlertinyClient("https://example.com", "secret-token")

    class TemplateResponse(FakeResponse): #pylint: disable=C0115,R0903
        """Réponse simulée pour la liste des templates."""
        def read(self) -> bytes:
            return b'[{"name":"service_down"}]'

    def open_request(*_args: object, **_kwargs: object) -> TemplateResponse:
        return TemplateResponse()

    monkeypatch.setattr(
        getattr(client, "_opener"),
        "open",
        open_request,
    )
    assert client.list_templates() == [{"name": "service_down"}]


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


@pytest.mark.parametrize("url,token,timeout", [
    ("ftp://example.com", "token", 1),
    ("https://", "token", 1),
    ("https://example.com#fragment", "token", 1),
    ("https://example.com", "", 1),
    ("https://example.com", "bad\rtoken", 1),
    ("https://example.com", "token", -1),
    ("https://example.com", "token", float("inf")),
    ("https://example.com", "token", float("-inf")),
])
def test_additional_invalid_client_configuration(url: str, token: str, timeout: float) -> None:
    """Refuse les autres URL, jetons et délais invalides."""
    with pytest.raises(ValueError):
        AlertinyClient(url, token, timeout)


@pytest.mark.parametrize("body,expected", [
    (b'{"detail":{"secret-token":"secret-token", "nested":[null, 1, true]}}',
     {"[REDACTED]": "[REDACTED]", "nested": [None, 1, True]}),
    (b'{"message":"secret-token"}', {"message": "[REDACTED]"}),
    (b'["secret-token", {"nested":"secret-token"}]', ["[REDACTED]", {"nested": "[REDACTED]"}]),
    (b'"secret-token"', "[REDACTED]"),
    (b'null', None),
    (b'not-json', None),
])
def test_http_error_detail_variants(
    monkeypatch: pytest.MonkeyPatch, body: bytes, expected: Any,
) -> None:
    """Masque les jetons dans les détails JSON ou ignore un corps invalide."""
    client = AlertinyClient("https://example.com", "secret-token")

    def fail(request: Request, timeout: float) -> None:
        raise HTTPError(request.full_url, 400, "failure", HTTPMessage(), io.BytesIO(body))

    monkeypatch.setattr(getattr(client, "_opener"), "open", fail)
    with pytest.raises(AlertinyHTTPError) as caught:
        client.list_mails()
    assert caught.value.status == 400
    assert caught.value.detail == expected


def test_invalid_success_response_is_network_error(monkeypatch: pytest.MonkeyPatch) -> None:
    """Signale une réponse de succès qui ne contient pas de JSON valide."""
    client = AlertinyClient("https://example.com", "secret-token")

    class InvalidResponse(FakeResponse): # pylint: disable=C0112,R0903
        """Réponse invalide pour tester le traitement des erreurs réseau."""
        def read(self) -> bytes:
            return b"invalid-json"

    def open_request(*_args: object, **_kwargs: object) -> InvalidResponse:
        return InvalidResponse()

    monkeypatch.setattr(
        getattr(client, "_opener"),
        "open",
        open_request,
    )
    with pytest.raises(AlertinyNetworkError):
        client.list_mails()


def test_base_url_prefix_and_identifier_escaping(monkeypatch: pytest.MonkeyPatch) -> None:
    """Conserve le préfixe de l'URL et encode les caractères réservés de l'identifiant."""
    client = AlertinyClient("https://example.com/prefix/", "secret-token")
    urls: list[str] = []

    def open_request(request: Request, timeout: float) -> FakeResponse: # pylint: disable=W0613
        urls.append(request.full_url)
        return FakeResponse()

    monkeypatch.setattr(getattr(client, "_opener"), "open", open_request)
    client.get_mail("a/b ?#é")
    assert urls == ["https://example.com/prefix/api/v1/mails/a%2Fb%20%3F%23%C3%A9"]
