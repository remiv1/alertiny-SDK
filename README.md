# alertiny-SDK

Dépôt du SDK pour Alertiny, l'outil d'envoi des alerte et autres modèles.

Ce dépôt contient trois clients indépendants pour l'API mail V1 : Python 3.10+,
Node.js 18+ et Java 17+ avec Maven. Chaque client permet de mettre un message en
file, lister les notifications, consulter un statut, relancer un échec et déclencher
une tentative immédiate.

La création retourne un identifiant et le statut `pending` après HTTP 202. Elle ne
garantit pas que le message a été livré. Pour suivre son traitement, utilisez son
identifiant ; la relance manuelle concerne les messages en échec. Les pièces jointes
ne sont pas prises en charge en V1.

## Configuration et sécurité

Fournissez l'URL de base du serveur Alertiny et un jeton Bearer. Utilisez HTTPS en
production : les clients vérifient les certificats avec le magasin de confiance du
système. HTTP reste utilisable pour les environnements locaux. Les redirections ne
sont pas suivies, aucun message n'est envoyé automatiquement une deuxième fois et
le délai réseau est configurable (30 secondes par défaut).

Les erreurs HTTP exposent le code et les détails JSON de l'API, y compris les détails
structurés de validation. Les erreurs réseau et de délai sont distinctes des erreurs
HTTP. Les exceptions et détails d'erreur masquent le jeton fourni au client.

## Python

Depuis un environnement virtuel et la racine du dépôt parent :

```bash
pip install ./sdk/python
```

```python
import os
from alertiny_sdk import AlertinyClient

client = AlertinyClient(os.environ["ALERTINY_URL"], os.environ["ALERTINY_TOKEN"])
queued = client.create_mail({
    "sender": "alerts@example.com",
    "template": "service_down.html",
    "jinja_values": [
            {"key": "service", "value": "API"},
            {"key": "hostname", "value": "host-01"},
    ],
    "recipient": [{"email": "ops@example.com"}],
})
status = client.get_mail(queued["id"])
```

Les autres méthodes sont `list_mails()`, `retry_mail(id)` et `process_mail(id)`.
Le délai est exprimé en secondes avec l'argument `timeout`. Les exceptions sont
`AlertinyHTTPError` (`status`, `detail`) et `AlertinyNetworkError`.

## Node.js

Depuis votre projet Node.js, installez le dossier `sdk/javascript` du dépôt parent :

```bash
npm install /chemin/vers/alertiny/sdk/javascript
```

```javascript
import { AlertinyClient } from '@alertiny/sdk';

const client = new AlertinyClient(process.env.ALERTINY_URL, process.env.ALERTINY_TOKEN);
const queued = await client.createMail({
    sender: 'alerts@example.com',
    template: 'service_down.html',
    jinja_values: [{ key: 'service', value: 'API' }, { key: 'hostname', value: 'host-01' }],
    recipient: [{ email: 'ops@example.com' }],
});
const status = await client.getMail(queued.id);
```

Les autres méthodes sont `listMails()`, `retryMail(id)` et `processMail(id)` ; elles
retournent des promesses. Le délai s'ajuste avec l'option `timeoutMs`. Les erreurs
sont `AlertinyHTTPError` (`status`, `detail`) et `AlertinyNetworkError`.

## Java

Installez le module dans votre dépôt Maven local avec `mvn -f sdk/java/pom.xml install`,
puis ajoutez la dépendance `io.alertiny:alertiny-sdk:0.1.0` à votre projet.

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ObjectNode;
import io.alertiny.sdk.AlertinyClient;

var client = new AlertinyClient(System.getenv("ALERTINY_URL"), System.getenv("ALERTINY_TOKEN"));
var mapper = new ObjectMapper();
ObjectNode payload = mapper.createObjectNode();
payload.put("sender", "alerts@example.com");
payload.put("template", "service_down.html");
payload.putArray("jinja_values").addObject().put("key", "service").put("value", "API");
payload.withArray("jinja_values").addObject().put("key", "hostname").put("value", "host-01");
payload.putArray("recipient").addObject().put("email", "ops@example.com");
var queued = client.createMail(payload);
var status = client.getMail(queued.get("id").asText());
```

Les autres méthodes sont `listMails()`, `retryMail(id)` et `processMail(id)`. Le
constructeur accepte une `Duration` pour le délai. Les réponses et détails d'erreur
sont des `JsonNode` Jackson ; les exceptions sont `AlertinyHttpException` et
`AlertinyNetworkException`.

## Tests

Les tests n'appellent aucun serveur Alertiny, SMTP ou IMAP :

```bash
python -m pytest sdk/python/tests
npm --prefix sdk/javascript test
mvn -f sdk/java/pom.xml test
```

Le dépôt parent référence ce projet comme sous-module Git. Un nouveau commit SDK
doit être publié sur son dépôt avant que d'autres clones puissent récupérer le commit
référencé par le dépôt parent.
