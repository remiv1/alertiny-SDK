# Alertiny SDK pour Node.js

Client Node.js 18+ pour l'API mail Alertiny. Fournissez l'URL de base du serveur et un jeton Bearer ; les méthodes retournent des promesses.

```javascript
import { AlertinyClient } from '@alertiny/sdk';

const client = new AlertinyClient('https://alertiny.example.com', process.env.ALERTINY_TOKEN);
const mail = await client.getMail('identifiant');
```

Les méthodes `createMail`, `listMails`, `getMail`, `retryMail` et `processMail` correspondent aux opérations de l'API V1. La création met en file le message et ne garantit pas sa livraison. La documentation complète est dans le README du SDK.
