# FleetOps — gestion de flotte automobile

FleetOps réunit une interface Vue 3, une API FastAPI et une base PostgreSQL.

## Lancement rapide

### Prérequis

Installez et démarrez [Docker Desktop](https://www.docker.com/products/docker-desktop/).

### Démarrer

Depuis la racine du projet :

```bash
docker compose up --build
```

C'est tout. Le premier lancement construit les images, prépare la base de données et ajoute automatiquement les données de démonstration.

Ouvrez ensuite :

- application : <http://localhost:5173>
- documentation API : <http://localhost:8000/docs>

Comptes de démonstration :

| Rôle | E-mail | Mot de passe |
| --- | --- | --- |
| Administrateur | `admin@fleetops.fr` | `FleetOps!2026` |
| Gestionnaire | `manager@fleetops.fr` | `FleetOps!2026` |

Pour arrêter le projet, faites `Ctrl+C`. Pour le lancer en arrière-plan :

```bash
docker compose up --build -d
```

Puis arrêtez-le avec :

```bash
docker compose down
```

Les données sont conservées entre les redémarrages.

## Commandes utiles

Afficher l'état des services :

```bash
docker compose ps
```

Afficher les journaux :

```bash
docker compose logs -f
```

Reconstruire après une modification des dépendances :

```bash
docker compose up --build
```

Réinitialiser entièrement les données locales :

```bash
docker compose down -v
docker compose up --build
```

> La commande avec `-v` supprime volontairement la base locale.

## Configuration facultative

Aucun fichier `.env` n'est nécessaire pour un usage local. Pour personnaliser les identifiants PostgreSQL, la clé JWT ou les durées de session, copiez `.env.example` vers `.env` avant le lancement :

```powershell
Copy-Item .env.example .env
```

Les valeurs de démonstration ne doivent pas être utilisées en production.

Par défaut, l'API et le frontend écoutent uniquement sur `127.0.0.1`. PostgreSQL reste accessible uniquement aux
services du réseau Docker. `API_BIND_ADDRESS` et `FRONTEND_BIND_ADDRESS` permettent de modifier l'exposition HTTP.
En production, utilisez `APP_ENV=production`, une `SECRET_KEY` aléatoire d'au moins 32 caractères et
`COOKIE_SECURE=true` derrière HTTPS ; l'API refuse de démarrer si ces exigences ne sont pas respectées.

Les sondes sont disponibles sur `/health/live` pour la disponibilité du processus et `/health/ready` pour la
disponibilité de l'API avec sa base de données. `/health` reste disponible pour compatibilité.

## Développement sans Docker

Cette partie est uniquement utile pour travailler séparément sur l'API ou l'interface.

Backend, depuis `backend/` :

```bash
python -m venv .venv
python -m pip install -e ".[dev]"
alembic upgrade head
python -m app.db.seed
fastapi dev
```

Frontend, depuis `frontend/` :

```bash
npm install
npm run dev
```

## Tests

Backend :

```bash
cd backend
python -m ruff check app tests
python -m pytest -p no:cacheprovider
```

Frontend :

```bash
cd frontend
npm run build
npm run test:unit
```

## Architecture

- `backend/app/` : API, services métier, modèles et sécurité
- `backend/alembic/` : migrations PostgreSQL
- `frontend/src/` : application Vue 3/Vuetify
- `docker-compose.yml` : lancement complet du projet

L'API est disponible sous `/api/v1`. Les autorisations sont toujours contrôlées par le backend.
