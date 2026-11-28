"""Objets de requête pour l'API mail Alertiny."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Recipient:
    """Destinataire d'une notification."""

    email: str


@dataclass
class JinjaValue:
    """Valeur d'une variable du template."""

    key: str
    value: str


@dataclass
class MailRequest:
    """Données nécessaires à la création ou à l'envoi d'une notification."""

    sender: str
    template: str
    jinja_values: list[JinjaValue]
    recipient: list[Recipient]
    subject: str | None = None
    attachments: list[str] = field(default_factory=list[str])
