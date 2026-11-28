# Alertiny SDK pour Java

[![SDK 0.1.0](https://img.shields.io/badge/SDK-0.1.0-blue)](../README.md)
![Java 17+](https://img.shields.io/badge/Java-17%2B-ED8B00)
[![Licence Apache 2.0](https://img.shields.io/badge/Licence-Apache%202.0-blue)](../LICENSE)
![Coverage](https://img.shields.io/badge/Coverage_Statement-84.8%25-yellow)

[![Logo](https://raw.githubusercontent.com/remiv1/alertiny/main/docs/logo.png)](https://raw.githubusercontent.com/remiv1/alertiny/main/docs/logo.png)

Client Java 17+ pour l'API Alertiny V1. Les réponses et les détails d'erreur sont des
`JsonNode` Jackson.

## Installation

Le paquet est distribué sur GitHub Packages. Même pour un paquet public,
GitHub demande un compte et un jeton personnel classique ayant la permission
`read:packages`.

Ajoutez le registre au `pom.xml` de votre projet :

```xml
<repositories>
    <repository>
        <id>github</id>
        <url>https://maven.pkg.github.com/remiv1/alertiny-SDK</url>
    </repository>
</repositories>
```

Dans votre `~/.m2/settings.xml`, configurez un serveur ayant le même identifiant :

```xml
<settings>
    <servers>
        <server>
            <id>github</id>
            <username>${env.GITHUB_USERNAME}</username>
            <password>${env.GITHUB_TOKEN}</password>
        </server>
    </servers>
</settings>
```

Renseignez ces variables dans votre environnement avec votre nom d'utilisateur
GitHub et votre jeton, sans les enregistrer dans le dépôt. Dans GitHub Actions,
`GITHUB_TOKEN` peut être utilisé avec les permissions de lecture appropriées.
Ajoutez ensuite la dépendance à votre projet :

```xml
<dependency>
    <groupId>io.alertiny</groupId>
    <artifactId>alertiny-sdk</artifactId>
    <version>0.1.0</version>
</dependency>
```

Pour développer depuis le dépôt parent, l'installation locale reste possible avec
`mvn -f sdk/java/pom.xml install`.

## Préparer et envoyer un mail

Renseignez `ALERTINY_URL` et `ALERTINY_TOKEN` dans votre environnement. Utilisez HTTPS
en production.

```java
import com.fasterxml.jackson.databind.JsonNode;
import io.alertiny.sdk.AlertinyClient;
import io.alertiny.sdk.AlertinyHttpException;
import io.alertiny.sdk.AlertinyNetworkException;
import io.alertiny.sdk.MailRequest;
import java.time.Duration;
import java.util.List;

public class ExempleAlertiny {
    public static void main(String[] args) {
        var client = new AlertinyClient(
            System.getenv("ALERTINY_URL"), System.getenv("ALERTINY_TOKEN"), Duration.ofSeconds(30));
        var request = new MailRequest(
            "alerts@example.com", "service_down.html",
            List.of(new MailRequest.JinjaValue("service", "API"),
                    new MailRequest.JinjaValue("hostname", "host-01")),
            List.of(new MailRequest.Recipient("ops@example.com")));

        try {
            JsonNode draft = client.createMail(request);
            String mailId = draft.get("id").asText();
            System.out.println(draft.get("status").asText() + " : " + draft.get("subject").asText());
            // draft.get("html") contient l'aperçu rendu, potentiellement sensible.

            JsonNode result;
            try {
                result = client.processMail(mailId);
            } catch (AlertinyNetworkException error) {
                result = client.getMail(mailId);
            }
            System.out.println(result.path("status") + " " + result.path("error") + " " + result.path("imap_uid"));
        } catch (AlertinyHttpException error) {
            System.err.println("Erreur API : " + error.getStatus());
        } catch (AlertinyNetworkException error) {
            System.err.println("API inaccessible ou délai réseau dépassé");
        }
    }
}
```

`createMail` crée un brouillon `draft` sans l'envoyer. `processMail` le confirme et
attend une tentative SMTP et, après succès, la copie IMAP. Une réponse HTTP réussie
ne garantit pas l'état `sent` : vérifiez `status` et `error`. Si le délai expire,
consultez l'identifiant avec `getMail` avant toute autre action : l'envoi peut encore
se poursuivre côté serveur. Les SDK ne relancent pas automatiquement la requête.

`imap_uid` peut être `null` si le serveur ne fournit pas d'identifiant ; utilisez aussi
`imap_folder` et `imap_uidvalidity`. Les réponses de suivi ne contiennent ni le HTML ni
les destinataires. Pour afficher l'aperçu dans une page web, isolez-le dans une iframe
`sandbox`.

## Envoi direct et configuration

Avec les objets `client` et `request` de l'exemple précédent, mettez un autre mail en
file sans étape d'aperçu :

```java
JsonNode queued = client.sendMail(request);
System.out.println(queued.get("id") + " " + queued.get("status"));
```

Pour inspecter la configuration et les templates disponibles :

```java
JsonNode health = client.getHealth(); // route publique, sans jeton Bearer
JsonNode config = client.getConfig(); // ne contient pas les mots de passe
JsonNode templates = client.listTemplates();
JsonNode template = client.getTemplate("service_down");
System.out.println(health.path("API") + " " + config.path("smtp").path("server") + " " + template.path("variables"));
```

## Méthodes de `AlertinyClient`

| Méthode | Résultat et comportement |
| --- | --- |
| `new AlertinyClient(baseUrl, token, timeout)` | Crée un client ; `timeout` est une `Duration` facultative, 30 secondes par défaut. |
| `createMail(payload)` | Crée un brouillon et retourne `id`, `status`, `subject`, `html`. |
| `sendMail(payload)` | Met directement le mail en file ; retourne `id` et `status`. |
| `listMails()` | Retourne les états publics dans `mails`. |
| `getMail(id)` | Retourne l'état public d'un mail. |
| `retryMail(id)` | Remet en file un mail en échec. |
| `processMail(id)` | Confirme un brouillon et retourne l'état après tentative. |
| `getConfig()` | Retourne la configuration mail, sans mots de passe. |
| `listTemplates()` | Retourne la liste des templates et variables déclarés. |
| `getTemplate(name)` | Retourne un template par son nom logique. |
| `getHealth()` | Retourne le diagnostic public, sans envoyer le jeton. |

`AlertinyHttpException` expose `getStatus()` et `getDetail()` ;
`AlertinyNetworkException` signale une erreur de transport, un délai expiré ou une
réponse JSON invalide.

## Modèles

`MailRequest` accepte `sender`, `template`, `jinjaValues` et `recipient` ; le
constructeur complet accepte aussi `subject` et `attachments`. Le constructeur court
utilise un sujet nul et une liste vide de pièces jointes. Les variables utilisent
`new MailRequest.JinjaValue(key, value)` et les destinataires
`new MailRequest.Recipient(email)`. Un `JsonNode` équivalent reste accepté par
`createMail` et `sendMail` ; la clé JSON des variables est `jinja_values`.

L'API valide les adresses et les variables propres au template ; les pièces jointes
sont refusées en V1. Le champ `sender` est validé, mais l'expéditeur effectif est celui
configuré sur le serveur. Voir la [documentation commune des SDK](../README.md).
