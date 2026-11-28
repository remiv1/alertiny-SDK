# Alertiny SDK pour Node.js

[![SDK 0.1.0](https://img.shields.io/badge/SDK-0.1.0-blue)](../README.md)
![Node.js 18+](https://img.shields.io/badge/Node.js-18%2B-339933?logo=nodedotjs&logoColor=white)
[![Licence Apache 2.0](https://img.shields.io/badge/Licence-Apache%202.0-blue)](../LICENSE)
![Coverage](https://img.shields.io/badge/Coverage_Statement-96.49%25-yellow)

[![Logo](https://raw.githubusercontent.com/remiv1/alertiny/main/docs/logo.png)](https://raw.githubusercontent.com/remiv1/alertiny/main/docs/logo.png)

Client Node.js 18+ pour l'API Alertiny V1. Toutes les méthodes réseau retournent des
promesses ; les déclarations TypeScript sont incluses dans le paquet.

## Installation

Le paquet est distribué sur GitHub Packages. Même pour un paquet public,
GitHub demande une authentification avec un compte GitHub et un jeton personnel
classique ayant la permission `read:packages`.

Connectez-vous au registre ; saisissez votre nom d'utilisateur GitHub et votre
jeton lorsque npm les demande :

```bash
npm login --scope=@remiv1 --registry=https://npm.pkg.github.com --auth-type=legacy
```

Depuis votre projet Node.js, installez ensuite le paquet :

```bash
npm install @remiv1/alertiny
```

La connexion configure le registre pour le scope `@remiv1`. Ne partagez pas le
fichier de configuration utilisateur contenant le jeton. Dans GitHub Actions,
`GITHUB_TOKEN` peut être utilisé avec les permissions de lecture appropriées.

Pour développer depuis le dépôt parent, l'installation locale reste possible :

```bash
npm install /chemin/vers/alertiny/sdk/javascript
```

## Préparer et envoyer un mail

Renseignez `ALERTINY_URL` et `ALERTINY_TOKEN` dans votre environnement. Utilisez HTTPS
en production.

```javascript
import {
    AlertinyClient, AlertinyHTTPError, AlertinyNetworkError,
    JinjaValue, MailRequest, Recipient,
} from '@remiv1/alertiny';

const client = new AlertinyClient(process.env.ALERTINY_URL, process.env.ALERTINY_TOKEN, {
    timeoutMs: 30000,
});
const request = new MailRequest({
    sender: 'alerts@example.com',
    template: 'service_down.html',
    jinja_values: [new JinjaValue('service', 'API'), new JinjaValue('hostname', 'host-01')],
    recipient: [new Recipient('ops@example.com')],
});

try {
    const draft = await client.createMail(request);
    console.log(draft.status, draft.subject);
    // draft.html contient l'aperçu rendu ; il peut contenir des données sensibles.

    let result;
    try {
        result = await client.processMail(draft.id);
    } catch (error) {
        if (!(error instanceof AlertinyNetworkError)) throw error;
        result = await client.getMail(draft.id);
    }
    console.log(result.status, result.error, result.imap_uid);
} catch (error) {
    if (error instanceof AlertinyHTTPError) console.error('Erreur API :', error.status);
    else if (error instanceof AlertinyNetworkError) console.error('API inaccessible ou délai dépassé');
    else throw error;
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

Pour mettre un autre mail en file sans étape d'aperçu :

```javascript
const queued = await client.sendMail(request);
console.log(queued.id, queued.status); // pending : livraison ultérieure par le scheduler
```

Pour inspecter la configuration et les templates disponibles :

```javascript
const health = await client.getHealth(); // route publique, sans jeton Bearer
const config = await client.getConfig(); // ne contient pas les mots de passe
const templates = await client.listTemplates();
const template = await client.getTemplate('service_down');
console.log(health.API, config.smtp.server, template.variables);
```

## Méthodes de `AlertinyClient`

| Méthode | Résultat et comportement |
| --- | --- |
| `new AlertinyClient(baseUrl, token, { timeoutMs })` | Crée un client ; délai en millisecondes, 30 000 par défaut. |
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

`AlertinyHTTPError` expose `status` et `detail` ; `AlertinyNetworkError` signale une
erreur de transport, un délai expiré ou une réponse JSON invalide.

## Modèles

`MailRequest` accepte un objet avec `sender`, `template`, `jinja_values` et `recipient` ;
`subject` est facultatif et `attachments` vaut une liste vide par défaut. Les variables
utilisent `new JinjaValue(key, value)` et les destinataires `new Recipient(email)`. Un
objet JSON équivalent reste accepté par `createMail` et `sendMail`.

L'API valide les adresses et les variables propres au template ; les pièces jointes
sont refusées en V1. Le champ `sender` est validé, mais l'expéditeur effectif est celui
configuré sur le serveur. Voir la [documentation commune des SDK](../README.md).
