# Alertiny SDK pour Python

Client Python 3.10+ pour l'API mail Alertiny. Configurez l'URL de base du serveur, un jeton Bearer et, si nécessaire, le délai réseau en secondes.

```python
from alertiny_sdk import AlertinyClient

client = AlertinyClient("https://alertiny.example.com", "jeton")
mail = client.get_mail("identifiant")
```

Les méthodes `create_mail`, `list_mails`, `get_mail`, `retry_mail` et `process_mail` correspondent aux opérations de l'API V1. La création met en file le message et ne garantit pas sa livraison. La documentation complète est disponible dans le README du dépôt SDK.
