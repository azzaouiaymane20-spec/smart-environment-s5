# Projet Cloud & IoT S5 — Smart Environment

Surveillance et régulation de 3 salles (`salle1`, `salle2`, `salle3`) : capteurs Python → Mosquitto → Node-RED → PostgreSQL + tableau de bord.

## Lancement
Docker Desktop doit être démarré. Dans le dossier `smart-env` :

```bash
docker compose down -v          # une seule fois : supprime les anciens volumes (données effacées)
docker compose up -d --build
docker compose ps
```

Aucune commande `mosquitto_passwd`, installation de palette ou importation de flux n'est nécessaire.

| Interface | Adresse |
|---|---|
| Tableau de bord | http://localhost:1880/dashboard/salles |
| Éditeur Node-RED | http://localhost:1880 |
| PostgreSQL | `localhost:5433` (depuis la machine hôte) |

Identifiants : `NODERED_ADMIN_USER` / `NODERED_ADMIN_PASSWORD` du fichier `.env`.
**Changez les mots de passe  avant la démonstration**, puis relancez avec `down -v` et `up -d --build`.

## Démonstration
1. **Simuler dégradation** : état CRITIQUE → alerte → ventilation ON → retour à la normale.
2. **Injecter JSON invalide** : l'erreur est journalisée, le système continue.
3. **Forcer ON / OFF**, puis **Mode Automatique**.
4. **Base de données** :
```bash
docker compose exec postgres psql -U smartenv_admin -d smartenv -c "SELECT * FROM telemetry ORDER BY id DESC LIMIT 5;"
docker compose exec postgres psql -U smartenv_admin -d smartenv -c "SELECT * FROM alerts ORDER BY id DESC LIMIT 5;"
docker compose exec postgres psql -U smartenv_admin -d smartenv -c "SELECT * FROM commands ORDER BY id DESC LIMIT 5;"
```
5. **Persistance** : `docker compose restart`, les données et le flux sont conservés.

## En cas de problème
`docker compose logs --tail 50 broker nodered postgres capteurs`

Le flux `nodered/flows.json` n'est copié qu'au premier démarrage, pour ne pas écraser vos modifications faites dans l'éditeur. Après modification du fichier : `docker compose down -v` puis `up -d --build`.

## Rôle de chaque fichier

| Fichier | Rôle |
|---|---|
| `docker-compose.yml` | Décrit et relie les 4 conteneurs |
| `.env` | Mots de passe et réglages |
| `capteurs/salles.py` | Simule les capteurs et les ventilateurs |
| `mqtt/` | Broker qui transporte les messages |
| `nodered/flows.json` | Règles, base de données et interface |
| `nodered/settings.js` | Page de connexion et sécurité |
| `base/tables.sql` | Création des tables |

## Parcours d'une mesure
1. `salles.py` publie un JSON sur `env/<salle>/telemetry`.
2. Mosquitto le transmet à Node-RED.
3. Node-RED calcule l'état et enregistre la mesure dans PostgreSQL.
4. Si l'état est critique, Node-RED publie `ON` sur `env/<salle>/cmd/ventilation`.
5. Le simulateur applique l'ordre et confirme sur `env/<salle>/actuator/state`.
6. L'interface se met à jour chaque seconde.

## Seuils (par salle)
| Indicateur | Attention | Critique |
|---|---|---|
| CO₂ | 900 ppm | 1200 ppm |
| Température | 26 °C | 29 °C |
| Humidité | 65 % | 75 % |

Choisissez la salle dans **Seuils par salle**, puis déplacez les curseurs.

