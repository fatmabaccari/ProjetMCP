# ProjetMCP — Assistant de cybersécurité

Assistant local de cybersécurité composé d’un agent en ligne de commande et de deux serveurs MCP. Il collecte des informations sur les journaux d’authentification et l’activité réseau, puis peut demander à un modèle local Ollama de les analyser et de formuler des recommandations.

> Les outils réseau doivent être utilisés uniquement sur des machines et des réseaux pour lesquels vous disposez d’une autorisation.

## Sommaire

- [Présentation et objectifs](#présentation-et-objectifs)
- [Architecture](#architecture)
- [Technologies](#technologies)
- [Structure du projet](#structure-du-projet)
- [Prérequis et installation](#prérequis-et-installation)
- [Lancement](#lancement)
- [Configuration](#configuration)
- [Outils MCP](#outils-mcp)
- [Tests et perspectives](#tests-et-perspectives)

## Présentation et objectifs

Le projet fournit des outils de démonstration pour examiner des journaux SSH et l’activité réseau locale. L’agent `agent.py` propose quatre scénarios interactifs :

1. repérer des tentatives répétées de connexion SSH échouées ;
2. examiner des ports sur l’hôte local ;
3. lister les connexions réseau établies ;
4. rassembler des résultats et demander à Ollama de produire un rapport en français.

Les résultats bruts sont obtenus auprès des serveurs MCP. L’interprétation en langage naturel est réalisée séparément par le modèle Ollama configuré dans l’agent.

## Architecture

```text
Utilisateur
    │
    ▼
agent.py (interface CLI)
    ├── sous-processus + JSON-RPC sur stdin/stdout ──► network_server.py
    ├── sous-processus + JSON-RPC sur stdin/stdout ──► log_server.py
    └── requête HTTP POST ───────────────────────────► Ollama (/api/chat)
```

- **Agent CLI** : affiche les scénarios, appelle les outils des serveurs par sous-processus et transmet leur résultat à Ollama.
- **Serveur réseau** : expose des outils MCP de diagnostic réseau.
- **Serveur de journaux** : expose des outils MCP d’analyse des échecs d’authentification SSH.
- **Ollama** : reçoit les données et le prompt de l’agent ; son serveur doit être accessible localement.

Les serveurs MCP utilisent le transport `stdio`. Le projet ne définit pas de serveur HTTP REST ni de routes HTTP destinées aux clients du projet. L’appel HTTP présent est celui de l’agent vers l’API Ollama.

## Technologies

| Technologie | Rôle observé |
|---|---|
| Python | Agent CLI et implémentation des serveurs. L’environnement virtuel présent a été créé avec Python 3.11.9. |
| FastMCP (`mcp.server.fastmcp`) | Déclaration et exécution des outils MCP sur `stdio`. |
| `requests` | Requête HTTP de l’agent vers Ollama. |
| `psutil` | Lecture des connexions actives et des compteurs d’E/S réseau. |
| Ollama | Service de modèle local appelé par l’agent. |
| Mistral | Nom du modèle fixé dans `agent.py` (`mistral`). |
| JSON / YAML | Configuration des clients MCP dans les fichiers fournis. |

Les imports du code nécessitent les paquets Python `mcp`, `requests` et `psutil`. Aucun fichier de dépendances (`requirements.txt` ou équivalent) n’est présent ; leurs versions ne sont donc pas spécifiées par le projet.

## Structure du projet

```text
ProjetMCP/
├── agent.py                   # Interface CLI, scénarios, appels MCP et Ollama
├── network_server.py          # Outils MCP de diagnostic réseau
├── log_server.py              # Outils MCP d’analyse des journaux SSH
├── simulated_auth.log         # Exemple de journal présent dans le projet
├── network_mcp.log            # Fichier de journalisation présent
├── openclaw_config.json       # Configuration MCP et Ollama pour OpenClaw
├── config/
│   └── mcporter.json          # Déclaration des serveurs MCP pour mcporter
├── .continue/
│   └── config.yaml            # Configuration de Continue
├── venv/                      # Environnement virtuel Python présent localement
└── Rapport_Mcp_Cybersecurite_FatmaBaccari_OumaimaAssili_MolkaMhadhb .pdf
                               # Rapport PDF présent à la racine
```

Le serveur de journaux utilise `auth_test.log` et le crée avec des entrées d’exemple s’il n’existe pas. Ce fichier est donc généré à l’exécution et n’est pas le fichier `simulated_auth.log` présent à la racine.

## Prérequis et installation

- Python 3.11 (l’environnement présent indique la version 3.11.9 ; aucune version minimale n’est déclarée dans le code).
- Ollama installé et démarré localement.
- Le modèle `mistral` disponible dans Ollama, conformément à la constante de `agent.py`.
- Les paquets Python `mcp`, `requests` et `psutil`.

Depuis la racine du projet, sous Windows PowerShell, un environnement neuf peut être préparé ainsi :

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install mcp requests psutil
```

Le dépôt ne fournit pas de script d’installation ni de manifeste verrouillant les versions.

## Lancement

### Agent interactif

Après avoir démarré Ollama et vérifié la disponibilité du modèle `mistral`, lancez depuis la racine :

```powershell
python agent.py
```

Choisissez ensuite `1`, `2`, `3` ou `4` dans le menu, ou `q` pour quitter. L’agent démarre les scripts MCP concernés comme sous-processus. Ceux-ci communiquent via leur entrée et sortie standard ; il n’est pas nécessaire de lancer les serveurs séparément pour utiliser les scénarios de l’agent.

### Docker Compose

Aucun `Dockerfile` ni fichier Compose (`compose.yaml`, `docker-compose.yml` ou équivalent) n’est présent. Le projet ne peut donc pas être lancé avec une commande `docker compose up` sur la base des fichiers actuels. Il n’existe pas non plus de procédure Docker Compose vérifiable à documenter sans ajouter de configuration, ce qui dépasse le périmètre de ce README.

## Configuration

### Variables d’environnement

Aucune variable d’environnement n’est lue par les scripts ; aucun fichier `.env` n’est présent. Les paramètres suivants sont codés directement dans `agent.py` :

| Paramètre | Valeur actuelle |
|---|---|
| URL Ollama | `http://localhost:11434/api/chat` |
| Modèle | `mistral` |
| Délai maximal de la requête Ollama | 120 secondes |

Pour changer ces valeurs, le code doit actuellement être modifié.

### Clients MCP

- `openclaw_config.json` déclare Ollama avec le modèle `mistral` et les serveurs `network` et `logs`.
- `config/mcporter.json` déclare les serveurs `network` et `logs`.
- `.continue/config.yaml` déclare un modèle Ollama `llama3.2:3b` et le serveur réseau.

Les fichiers `config/mcporter.json` et `.continue/config.yaml` contiennent des chemins absolus vers un autre emplacement Windows que le dossier actuel du projet. Ils doivent être adaptés à l’installation locale avant utilisation avec ces clients. Les configurations indiquent des choix de modèles différents ; l’agent CLI, lui, utilise `mistral`.

## Outils MCP

Les fonctions ci-dessous sont les outils déclarés par les serveurs MCP, et non des routes REST. Leurs arguments correspondent aux paramètres Python des fonctions.

### Serveur réseau — `network_server.py`

| Outil | Arguments | Fonction |
|---|---|---|
| `scan_ports` | `host`, `port_range` (défaut : `1-1024`) | Vérifie les ports TCP indiqués et renvoie ceux qui répondent. Pour les plages de plus de 200 ports, le code ne teste que les ports connus listés dans `COMMON_PORTS`. |
| `ping_host` | `host`, `count` (défaut : `4`) | Lance la commande système `ping` et indique si l’hôte est joignable. |
| `check_connections` | Aucun | Retourne les connexions établies avec les adresses locale et distante et le nom du processus lorsque disponible. Signale comme suspectes les connexions distantes sur les ports `4444`, `5555`, `6666`, `1337` et `31337`. |
| `get_network_stats` | Aucun | Retourne les compteurs d’octets et de paquets envoyés et reçus. |
| `network_security_summary` | Aucun | Regroupe un scan localhost (ports `1-1024`), les connexions établies et les statistiques réseau. |

### Serveur de journaux — `log_server.py`

| Outil | Arguments | Fonction |
|---|---|---|
| `parse_auth_logs` | `n_lines` (défaut : `100`) | Analyse les dernières lignes du journal et extrait les échecs SSH reconnus par le motif utilisé dans le code. |
| `detect_bruteforce` | `threshold` (défaut : `5`) | Compte les échecs SSH par adresse IP sur les 500 dernières lignes et renvoie celles atteignant le seuil. |
| `get_failed_logins` | Aucun | Compte les échecs par nom d’utilisateur et renvoie les dix utilisateurs les plus fréquents. |
| `search_log_pattern` | `pattern`, `logfile` (défaut : vide) | Recherche une expression régulière dans le fichier indiqué s’il existe, sinon dans le journal d’exemple. Retourne au plus 50 lignes correspondantes. |
| `log_security_summary` | Aucun | Regroupe l’analyse des journaux, la détection avec seuil `5` et le décompte des utilisateurs en échec. |

Les serveurs renvoient des objets JSON avec des résultats et, selon l’outil, des indicateurs de succès, des compteurs ou des messages d’erreur. Le transport est MCP `stdio` ; les fichiers de configuration des clients déterminent comment ceux-ci lancent les scripts.

## Tests et perspectives

Aucune suite de tests du projet ni configuration de test n’a été trouvée. Le journal d’authentification d’exemple et sa génération automatique permettent d’alimenter les fonctions d’analyse, mais ne constituent pas des tests automatisés.

Pistes d’amélioration cohérentes avec les éléments manquants :

- ajouter un manifeste de dépendances avec versions vérifiées ;
- créer une suite de tests pour les outils MCP, les limites d’arguments et les cas d’erreur ;
- externaliser l’URL Ollama, le modèle et les chemins de journaux dans une configuration documentée ;
- rendre les configurations des clients indépendantes des chemins absolus d’une machine ;
- définir et tester une configuration Docker avant de documenter un lancement avec Compose.
