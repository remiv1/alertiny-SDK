"""Alertiny SDK Python interface stub."""
import __future__ as _future
import json as json # pylint: disable=C0414,W0611
import math as math # pylint: disable=C0414,W0611
from typing import Any as Any, Mapping as Mapping, cast as cast # pylint: disable=C0414,W0611
from urllib.error import HTTPError as HTTPError # pylint: disable=C0414,W0611
from urllib.parse import quote as quote, urlsplit as urlsplit # pylint: disable=C0414,W0611
from urllib.request import HTTPRedirectHandler as HTTPRedirectHandler # pylint: disable=C0414,W0611
from urllib.request import OpenerDirector, Request as Request, build_opener as build_opener # pylint: disable=C0414,W0611
from .models import MailRequest

annotations: _future._Feature # type: ignore

class AlertinyError(Exception): ... # pylint: disable=C0115

class AlertinyHTTPError(AlertinyError): # pylint: disable=C0115
    status: int
    detail: Any
    def __init__(self, status: int, detail: Any) -> None: ... # pylint: disable=W0613

class AlertinyNetworkError(AlertinyError): ... # pylint: disable=C0115

class _NoRedirect(HTTPRedirectHandler):
    def redirect_request( # pylint: disable=R0913,R0917
        self, req: Any, fp: Any, code: int, msg: str, headers: Any, newurl: str,
    ) -> None: ...

def _redact(value: Any, token: str) -> Any: ... # pylint: disable=W0613

class AlertinyClient: # pylint: disable=C0115
    _base_url: str
    _token: str
    _timeout: float
    _opener: OpenerDirector
    def __init__(self, base_url: str, token: str, timeout: float = 30.0) -> None: ... # pylint: disable=W0613
    def _request(
        self,
        method: str, # pylint: disable=W0613
        path: str, # pylint: disable=W0613
        payload: Mapping[str, Any] | None = None, # pylint: disable=W0613
        *,
        authenticated: bool = True, # pylint: disable=W0613
    ) -> Any: ...
    def create_mail(self, payload: Mapping[str, Any] | MailRequest) -> dict[str, Any]: ... # pylint: disable=W0613,C0116
    def send_mail(self, payload: Mapping[str, Any] | MailRequest) -> dict[str, Any]: ... # pylint: disable=W0613,C0116
    def list_mails(self) -> dict[str, Any]: ... # pylint: disable=C0116
    def get_mail(self, mail_id: str) -> dict[str, Any]: ... # pylint: disable=W0613,C0116
    def retry_mail(self, mail_id: str) -> dict[str, Any]: ... # pylint: disable=W0613,C0116
    def process_mail(self, mail_id: str) -> dict[str, Any]: ... # pylint: disable=W0613,C0116
    def get_config(self) -> dict[str, Any]: ... # pylint: disable=C0116
    def list_templates(self) -> list[dict[str, Any]]: ... # pylint: disable=C0116
    def get_template(self, name: str) -> dict[str, Any]: ... # pylint: disable=W0613,C0116
    def get_health(self) -> dict[str, Any]: ... # pylint: disable=C0116
