# Alertiny SDK pour Python

[![SDK 0.1.0](https://img.shields.io/badge/SDK-0.1.0-blue)](../README.md)
![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)
[![Licence Apache 2.0](https://img.shields.io/badge/Licence-Apache%202.0-blue)](../LICENSE)
![Coverage](https://img.shields.io/badge/Coverage_Statement-100%25-yellow)

[![Logo](https://raw.githubusercontent.com/remiv1/alertiny/main/docs/logo.png)](https://raw.githubusercontent.com/remiv1/alertiny/main/docs/logo.png)

Client Python 3.10+ pour l'API Alertiny V1. Il permet de préparer un brouillon,
confirmer son envoi, suivre sa livraison et consulter la configuration.

## Installation

Depuis la racine du dépôt parent, dans un environnement virtuel :

```bash
pip install alertiny
```

## Préparer et envoyer un mail

Renseignez `ALERTINY_URL` et `ALERTINY_TOKEN` dans votre environnement. L'URL
doit être celle de l'API ; privilégiez HTTPS en production.

```python
import os

from alertiny import (
    AlertinyClient, AlertinyHTTPError, AlertinyNetworkError,
    JinjaValue, MailRequest, Recipient,
)

client = AlertinyClient(os.environ["ALERTINY_URL"], os.environ["ALERTINY_TOKEN"], timeout=30)
request = MailRequest(
    sender="alerts@example.com",
    template="service_down.html",
    jinja_values=[JinjaValue("service", "API"), JinjaValue("hostname", "host-01")],
    recipient=[Recipient("ops@example.com")],
)

try:
    draft = client.create_mail(request)
    mail_id = draft["id"]
    print(draft["status"], draft["subject"])
    # draft["html"] contient l'aperçu rendu ; il peut contenir des données sensibles.

    try:
        result = client.process_mail(mail_id)
    except AlertinyNetworkError:
        # La confirmation peut encore être en cours côté serveur.
        result = client.get_mail(mail_id)

    print(result["status"], result.get("error"), result.get("imap_uid"))
except AlertinyHTTPError as error:
    print("Erreur API :", error.status)
except AlertinyNetworkError:
    print("API inaccessible ou délai réseau dépassé")
```

`create_mail` crée un brouillon `draft` sans l'envoyer. `process_mail` le confirme et
attend une tentative SMTP et, après succès, la copie IMAP. Une réponse HTTP réussie
ne garantit pas l'état `sent` : vérifiez `status` et `error`. En cas de délai expiré,
consultez l'identifiant avec `get_mail` avant toute autre action : l'envoi peut encore
se poursuivre côté serveur. Les SDK ne relancent pas automatiquement la requête.

`imap_uid` peut être `None` si le serveur ne fournit pas d'identifiant ; utilisez
également `imap_folder` et `imap_uidvalidity` pour l'interpréter. Les réponses de suivi
ne retournent ni le HTML ni les destinataires. Pour afficher l'aperçu dans une page
web, isolez-le dans une iframe `sandbox`.

## Envoi direct et configuration

Pour mettre un autre mail en file sans étape d'aperçu :

```python
queued = client.send_mail(request)
print(queued["id"], queued["status"])  # pending : livraison ultérieure par le scheduler
```

Pour inspecter la configuration et les templates disponibles :

```python
health = client.get_health()                 # route publique, sans jeton Bearer
config = client.get_config()                 # ne contient pas les mots de passe
templates = client.list_templates()
template = client.get_template("service_down")
print(health["API"], config["smtp"]["server"], template["variables"])
```

## Méthodes de `AlertinyClient`

| Méthode | Résultat et comportement |
| --- | --- |
| `AlertinyClient(base_url, token, timeout=30)` | Crée un client ; délai en secondes. |
| `create_mail(payload)` | Crée un brouillon et retourne `id`, `status`, `subject`, `html`. |
| `send_mail(payload)` | Met directement le mail en file ; retourne `id` et `status`. |
| `list_mails()` | Retourne les états publics dans `mails`. |
| `get_mail(mail_id)` | Retourne l'état public d'un mail. |
| `retry_mail(mail_id)` | Remet en file un mail en échec. |
| `process_mail(mail_id)` | Confirme un brouillon et retourne l'état après tentative. |
| `get_config()` | Retourne la configuration mail, sans mots de passe. |
| `list_templates()` | Retourne la liste des templates et variables déclarés. |
| `get_template(name)` | Retourne un template par son nom logique. |
| `get_health()` | Retourne le diagnostic public, sans envoyer le jeton. |

Les réponses sont des dictionnaires, sauf `list_templates()` qui retourne une liste.
`AlertinyHTTPError` expose `status` et `detail` ; `AlertinyNetworkError` signale une
erreur de transport, un délai expiré ou une réponse JSON invalide.

## Modèles

`MailRequest` accepte `sender`, `template`, `jinja_values` et `recipient` ; `subject`
est facultatif et `attachments` vaut une liste vide par défaut. Les variables utilisent
`JinjaValue(key, value)` et les destinataires `Recipient(email)`. Un dictionnaire JSON
équivalent reste accepté par `create_mail` et `send_mail`.

L'API valide les adresses et les variables propres au template ; les pièces jointes
sont refusées en V1. Le champ `sender` est validé, mais l'expéditeur effectif est celui
configuré sur le serveur. Voir la [documentation commune des SDK](../README.md).
