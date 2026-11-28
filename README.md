# alertiny-SDK

[![SDK 0.1.0](https://img.shields.io/badge/SDK-0.1.0-blue)](README.md)
![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)
![Node.js 18+](https://img.shields.io/badge/Node.js-18%2B-339933?logo=nodedotjs&logoColor=white)
![Java 17+](https://img.shields.io/badge/Java-17%2B-ED8B00)
[![Licence Apache 2.0](https://img.shields.io/badge/Licence-Apache%202.0-blue)](LICENSE)

[![Logo](https://raw.githubusercontent.com/remiv1/alertiny/main/docs/logo.png)](https://raw.githubusercontent.com/remiv1/alertiny/main/docs/logo.png)

Clients SDK pour l'API d'envoi d'alertes Alertiny.

Ce dépôt contient trois clients indépendants pour l'API mail V1 : Python 3.10+, Node.js 18+ et Java 17+ avec Maven. Chaque client permet de préparer un brouillon, lister les notifications, consulter un statut, relancer un échec et déclencher une tentative immédiate.

Les guides détaillés présentent installation, exemples et méthodes pour [Python](python/README.md), [Node.js](javascript/README.md) et [Java](java/README.md).

La création retourne un identifiant, le statut `draft`, le sujet et le HTML après HTTP 202. Confirmez l'envoi avec `process_mail(id)` ou `processMail(id)`. L'envoi direct avec `send_mail(payload)` ou `sendMail(payload)` met immédiatement la notification en file. Pour suivre son traitement, utilisez son identifiant ; la relance manuelle concerne les messages en échec. Les pièces jointes ne sont pas prises en charge en V1.

Les objets `MailRequest`, `Recipient` et `JinjaValue` facilitent la construction des requêtes ; les dictionnaires ou objets JSON bruts restent acceptés. `subject` est facultatif et `attachments` vaut une liste vide par défaut. Les SDK ne valident pas les adresses ni les variables propres aux templates : l'API reste responsable de la validation, y compris du refus des pièces jointes en V1.

Les trois clients exposent aussi la configuration mail, la liste et le détail des templates, ainsi que le diagnostic public `/health`. Ce dernier est appelé sans jeton Bearer ; les routes `/api/v1` sont authentifiées.

## Configuration et sécurité

Fournissez l'URL de base du serveur Alertiny et un jeton Bearer. Utilisez HTTPS en production : les clients vérifient les certificats avec le magasin de confiance du système. HTTP reste utilisable pour les environnements locaux. Les redirections ne sont pas suivies, aucun message n'est envoyé automatiquement une deuxième fois et le délai réseau est configurable (30 secondes par défaut).

Si le délai expire pendant la confirmation, l'envoi peut encore se poursuivre côté serveur. Consultez le statut avec `get_mail(id)` ou `getMail(id)` avant toute autre action ; les SDK ne relancent pas automatiquement la requête.

Les erreurs HTTP exposent le code et les détails JSON de l'API, y compris les détails structurés validation. Les erreurs réseau et de délai sont distinctes des erreurs HTTP. Les exceptions détails d'erreur masquent le jeton fourni au client.

## Méthodes des clients

| Opération | Python | Node.js et Java |
| --- | --- | --- |
| Créer un brouillon et son aperçu | `create_mail(payload)` | `createMail(payload)` |
| Mettre directement en file | `send_mail(payload)` | `sendMail(payload)` |
| Lister les mails | `list_mails()` | `listMails()` |
| Consulter un mail | `get_mail(id)` | `getMail(id)` |
| Relancer un échec | `retry_mail(id)` | `retryMail(id)` |
| Confirmer un brouillon | `process_mail(id)` | `processMail(id)` |
| Consulter la configuration mail | `get_config()` | `getConfig()` |
| Lister les templates | `list_templates()` | `listTemplates()` |
| Consulter un template | `get_template(name)` | `getTemplate(name)` |
| Consulter le diagnostic public | `get_health()` | `getHealth()` |

Une réponse HTTP réussie à la confirmation ne garantit pas l'état `sent` : consultez `status` et `error`. Les réponses de suivi ne contiennent ni le HTML ni les destinataires ; l'aperçu rendu n'est retourné qu'à la création du brouillon.

## Python

Depuis un environnement virtuel et la racine du dépôt parent :

```bash
pip install ./sdk/python
```

```python
import os
from alertiny import AlertinyClient, JinjaValue, MailRequest, Recipient

client = AlertinyClient(os.environ["ALERTINY_URL"], os.environ["ALERTINY_TOKEN"])
queued = client.create_mail(MailRequest(
    sender="alerts@example.com",
    template="service_down.html",
    jinja_values=[JinjaValue("service", "API"), JinjaValue("hostname", "host-01")],
    recipient=[Recipient("ops@example.com")],
))
status = client.process_mail(queued["id"])
```

Les autres méthodes sont `send_mail(payload)`, `list_mails()`, `get_mail(id)`, `retry_mail(id)`, `process_mail(id)`, `get_config()`, `list_templates()`, `get_template(name)` et `get_health()`. Le délai est exprimé en secondes avec l'argument `timeout`. Les exceptions sont `AlertinyHTTPError` (`status`, `detail`) et `AlertinyNetworkError`.

## Node.js

Après authentification sur GitHub Packages, installez le paquet depuis votre projet :

```bash
npm install @remiv1/alertiny
```

La configuration du registre et de l'authentification est décrite dans le [guide Node.js](javascript/README.md#installation).

```javascript
import { AlertinyClient, JinjaValue, MailRequest, Recipient } from '@remiv1/alertiny';

const client = new AlertinyClient(process.env.ALERTINY_URL, process.env.ALERTINY_TOKEN);
const queued = await client.createMail(new MailRequest({
    sender: 'alerts@example.com',
    template: 'service_down.html',
    jinja_values: [new JinjaValue('service', 'API'), new JinjaValue('hostname', 'host-01')],
    recipient: [new Recipient('ops@example.com')],
}));
const status = await client.processMail(queued.id);
```

Les autres méthodes sont `sendMail(payload)`, `listMails()`, `getMail(id)`, `retryMail(id)`, `processMail(id)`, `getConfig()`, `listTemplates()`, `getTemplate(name)` et `getHealth()` ; elles retournent des promesses. Le délai s'ajuste avec l'option `timeoutMs`. Les erreurs sont `AlertinyHTTPError` (`status`, `detail`) et `AlertinyNetworkError`.

## Java

Configurez GitHub Packages et ajoutez la dépendance `io.alertiny:alertiny-sdk:0.1.0` à votre projet, comme indiqué dans le [guide Java](java/README.md#installation).

```java
import io.alertiny.sdk.AlertinyClient;
import io.alertiny.sdk.MailRequest;
import java.util.List;

var client = new AlertinyClient(System.getenv("ALERTINY_URL"), System.getenv("ALERTINY_TOKEN"));
var payload = new MailRequest("alerts@example.com", "service_down.html",
    List.of(new MailRequest.JinjaValue("service", "API"),
            new MailRequest.JinjaValue("hostname", "host-01")),
    List.of(new MailRequest.Recipient("ops@example.com")));
var queued = client.createMail(payload);
var status = client.processMail(queued.get("id").asText());
```

Les autres méthodes sont `sendMail(payload)`, `listMails()`, `getMail(id)`, `retryMail(id)`, `processMail(id)`, `getConfig()`, `listTemplates()`, `getTemplate(name)` et `getHealth()`. Le constructeur accepte une `Duration` pour le délai. Les réponses et détails d'erreur sont des `JsonNode` Jackson ; les exceptions sont `AlertinyHttpException` et `AlertinyNetworkException`.

## Tests

Depuis la racine du dépôt parent, installer les dépendances Python de `src/requirements.txt` dans un environnement virtuel et les outils JavaScript de développement avec `npm ci --prefix sdk/javascript`. Java 17 et Maven sont nécessaires pour la suite Java. Les scripts acceptent un interpréteur explicite avec `PYTHON=/chemin/vers/python`.

```bash
tests/test-sdk.sh --all
tests/test-sdk.sh --python --javascript --xml --html
tests/test-api.sh --xml --html
```

Le script SDK lance tous les langages par défaut ; `--python`, `--javascript` et `--java` sélectionnent les suites et peuvent être combinés. Les résultats et la couverture sont affichés au terminal. Les options indépendantes `--xml` et `--html` enregistrent respectivement les résultats JUnit et la couverture XML, et la couverture HTML, dans un répertoire unique sous `test-reports/`. Pour les rapports JUnit JavaScript, Node.js 18.15 ou supérieur est nécessaire ; le SDK reste utilisable à partir de Node.js 18. Les suites continuent après un échec et le script retourne alors un code non nul.

Les suites SDK fonctionnent hors ligne par défaut :

```bash
python -m pytest sdk/python/tests
npm --prefix sdk/javascript test
mvn -f sdk/java/pom.xml test
```

Depuis la racine du dépôt parent, `pytest tests/e2e/test_sdk_contract.py` vérifie les trois clients contre une API locale à base temporaire et transports SMTP/IMAP simulés. Node.js et Maven doivent être disponibles pour ce test.

Le dépôt parent référence ce projet comme sous-module Git. Un nouveau commit SDK doit être publié sur son dépôt avant que d'autres clones puissent récupérer le commit référencé par le dépôt parent.

## Publication des SDK Java et JavaScript

Le workflow GitHub Actions du dépôt SDK exécute les tests des deux clients sur
les branches et les pull requests. Les versions sont indépendantes et proviennent de `java/pom.xml` et `javascript/package.json` ; pour JavaScript, `javascript/package-lock.json` doit également être cohérent.

Sur un push vers `main`, chaque client est publié indépendamment si ses tests réussissent et si sa version est supérieure à toutes ses versions stables déjà publiées. Seules les versions stables au format `X.Y.Z` sont acceptées. Une version déjà publiée ou inférieure ne déclenche pas de publication. Une erreur de consultation de GitHub Packages bloque la publication du client concerné. Aucun tag n'est nécessaire.

La lecture des versions Java nécessite un jeton personnel GitHub classique du propriétaire du dépôt. Créez-le dans **Settings > Developer settings > Personal access tokens > Tokens (classic)** avec les scopes `read:packages` et `repo`, et une date d'expiration adaptée. Le scope `repo` est nécessaire pour les métadonnées Maven et donne aussi accès aux dépôts privés du compte : protégez ce jeton et révoquez-le s'il est compromis.

Dans le dépôt SDK, ouvrez **Settings > Secrets and variables > Actions > New repository secret**, nommez le secret `PACKAGES_READ_TOKEN` et saisissez le jeton directement dans GitHub. Si une organisation impose le SSO, autorisez le jeton auprès de celle-ci. Renouvelez le secret à l'expiration du jeton. Ne placez jamais sa valeur dans le dépôt ou les journaux.

Le workflow utilise `GITHUB_TOKEN` avec la permission `packages: write` pour publier et pour consulter les versions npm dans le registre GitHub Packages. Un paquet npm existant doit être lié au dépôt ou accorder l'accès au workflow ; une réponse 404 est traitée comme un paquet à publier pour la première fois. Vérifiez les permissions GitHub Actions du dépôt et, après la première publication, la visibilité des paquets. Le paquet npm peut nécessiter un passage manuel en visibilité publique ; ce changement est irréversible sur GitHub. La visibilité du paquet Maven est liée à celle du dépôt. Même publics, ces paquets nécessitent une authentification pour l'installation.
