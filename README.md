# ProjetMCP — Intelligent Cybersecurity Assistant

<p align="center">
  **A Python-based cybersecurity assistant powered by Model Context Protocol (MCP) and Large Language Models.**
</p>

<p align="center">
  ![Python](https://img.shields.io/badge/Python-3.11-blue?logo=python)
  ![MCP](https://img.shields.io/badge/Protocol-MCP-purple)
  ![AI](https://img.shields.io/badge/AI-Gemini%20%7C%20Ollama%20%7C%20Mistral-orange)
  ![Status](https://img.shields.io/badge/Status-Academic%20Project-informational)
</p>

## 1. Présentation du projet

**ProjetMCP** est un assistant intelligent de cybersécurité développé en Python. Il combine le **Model Context Protocol (MCP)** et les modèles de langage (LLM) afin de faciliter l'analyse des journaux d'authentification et de l'activité réseau.

Le projet repose sur un agent en ligne de commande et deux serveurs MCP spécialisés :

- **Network Security Server** : collecte des informations sur l'activité réseau et réalise des opérations de diagnostic.
- **Logs Security Server** : analyse les journaux d'authentification et recherche les comportements potentiellement suspects.
- **AI Agent** : coordonne les outils MCP et transmet leurs résultats à un modèle de langage pour produire une analyse en langage naturel.

L'objectif est de démontrer comment une architecture MCP peut connecter des outils techniques de cybersécurité à un assistant IA.

> **Avertissement :** les outils de diagnostic réseau doivent être utilisés uniquement sur des systèmes et des réseaux pour lesquels vous disposez d'une autorisation explicite.

## 2. Objectifs

Le projet vise à :

- Automatiser certaines opérations de diagnostic réseau.
- Analyser les tentatives de connexion SSH échouées.
- Identifier des indicateurs pouvant signaler une activité suspecte.
- Centraliser les résultats de plusieurs outils de sécurité.
- Exploiter un modèle de langage pour interpréter les résultats.
- Expérimenter l'intégration de serveurs MCP avec un agent IA.

## 3. Architecture technique

L'architecture est organisée autour de trois composants principaux.

```text
                         USER
                           |
                           v
                 +-------------------+
                 |   AI Agent (CLI)  |
                 | Python            |
                 +-------------------+
                           |
                MCP / JSON-RPC (stdio)
                    /             \
                   v               v
        +----------------+  +----------------+
        | Network MCP    |  | Logs MCP       |
        | Server         |  | Server         |
        +----------------+  +----------------+
                |                  |
                v                  v
        Network diagnostics   Authentication logs
        - Port scanning       - SSH failures
        - Ping                - Brute-force detection
        - Connections         - Log pattern search
        - Network statistics  - Security summaries
                \                  /
                 \                /
                  v              v
                  +--------------+
                  |  AI Analysis |
                  | Gemini       |
                  | Ollama       |
                  | Mistral      |
                  +--------------+
                           |
                           v
                 Security analysis
                 and recommendations
```

### Description des composants

| Composant | Responsabilité |
|---|---|
| AI Agent | Interface utilisateur, orchestration des outils et communication avec le LLM. |
| Network MCP Server | Exposition des fonctionnalités de diagnostic réseau. |
| Logs MCP Server | Exposition des fonctionnalités d'analyse des journaux. |
| LLM Provider | Interprétation des résultats et génération de recommandations. |

Les serveurs MCP communiquent avec le client via le transport **STDIO** et le protocole JSON-RPC.

L'agent utilise séparément des requêtes HTTP pour communiquer avec le fournisseur de modèle configuré.

## 4. Technologies utilisées

| Technologie | Utilisation |
|---|---|
| Python 3.11 | Développement de l'agent et des serveurs. |
| Model Context Protocol (MCP) | Communication entre l'agent et les outils spécialisés. |
| FastMCP | Création et exposition des outils MCP. |
| psutil | Collecte des informations sur les connexions et les statistiques réseau. |
| Requests | Communication HTTP avec les fournisseurs de modèles. |
| Gemini | Analyse intelligente via API. |
| Ollama | Exécution locale de modèles de langage. |
| Mistral | Modèle de langage alternatif. |
| JSON / YAML | Échange de données et configuration des clients MCP. |
| Pytest | Tests automatisés. |

## 5. Fonctionnalités

### 5.1 Network Security Server

Le serveur réseau expose cinq outils MCP :

| Outil | Description |
|---|---|
| `scan_ports` | Vérifie les ports TCP d'un hôte et identifie ceux qui répondent. |
| `ping_host` | Vérifie la disponibilité d'un hôte. |
| `check_connections` | Examine les connexions réseau établies. |
| `get_network_stats` | Récupère les compteurs de trafic réseau. |
| `network_security_summary` | Regroupe les principaux résultats du diagnostic réseau. |

**Exemple d'utilisation :**

L'agent peut demander un diagnostic de l'hôte local, récupérer les ports accessibles et examiner les connexions établies.

La détection des connexions suspectes repose sur une liste limitée de ports prédéfinis. Elle constitue un mécanisme de démonstration et non un système complet de détection d'intrusion.

### 5.2 Logs Security Server

Le serveur de journaux expose cinq outils MCP :

| Outil | Description |
|---|---|
| `parse_auth_logs` | Analyse les dernières lignes des journaux d'authentification. |
| `detect_bruteforce` | Recherche les adresses IP présentant plusieurs échecs de connexion. |
| `get_failed_logins` | Identifie les utilisateurs associés aux échecs d'authentification. |
| `search_log_pattern` | Recherche des motifs dans les journaux. |
| `log_security_summary` | Regroupe les principaux indicateurs de sécurité des journaux. |

Ces fonctionnalités permettent notamment d'étudier les tentatives répétées de connexion SSH et de repérer des comportements nécessitant une investigation.

### 5.3 AI Agent

L'agent constitue le point d'entrée du système.

Il permet de :

1. Sélectionner un scénario d'analyse.
2. Appeler les outils MCP nécessaires.
3. Récupérer leurs résultats structurés.
4. Transmettre les informations au modèle configuré.
5. Obtenir une synthèse et des recommandations en langage naturel.

L'IA facilite l'interprétation des résultats, mais ne remplace pas l'expertise d'un analyste en cybersécurité.

## 6. Structure du projet

La structure ci-dessous présente l'organisation logique du projet. Les fichiers de lancement et de configuration doivent correspondre à la version effectivement présente dans le dépôt.

```text
ProjetMCP/
│
├── src/
│   └── projetmcp/
│       ├── agent/
│       │   └── cli.py
│       │
│       ├── servers/
│       │   ├── network.py
│       │   └── logs.py
│       │
│       └── config.py
│
├── tests/
│   ├── test_characterization.py
│   └── ...
│
├── docs/
│
├── infrastructure/
│
├── .continue/
│   └── config.example.yaml
│
├── network_server.py
├── log_server.py
├── agent.py
│
├── .env.example
├── .gitignore
├── pyproject.toml
├── README.md
└── AUDIT.md
```

**Rôle des principaux dossiers :**

- `src/projetmcp/` : contient le code source organisé en modules.
- `agent/` : contient la logique de l'agent et son interface CLI.
- `servers/` : contient les serveurs MCP et leurs outils.
- `tests/` : regroupe les tests automatisés.
- `docs/` : accueille la documentation complémentaire.
- `.continue/` : contient un exemple de configuration du client Continue.
- `pyproject.toml` : définit les informations du package et ses dépendances.

Les fichiers `venv/`, `.env` et les configurations locales contenant des secrets ne doivent pas être publiés.

## 7. Installation et configuration

### Prérequis

- Windows, Linux ou macOS.
- Python 3.11.
- Git.
- Un fournisseur de modèle compatible : Gemini, Ollama ou Mistral.
- Une connexion Internet pour les fournisseurs distants.

### Cloner le projet

```bash
git clone <URL_DU_DEPOT>
cd ProjetMCP
```

### Créer un environnement virtuel

Sous Windows PowerShell :

```powershell
py -3.11 -m venv venv
.\venv\Scripts\Activate.ps1
```

### Installer les dépendances

Si le package est correctement déclaré dans `pyproject.toml` :

```powershell
python -m pip install --upgrade pip
pip install -e .
```

Pour exécuter les tests, installer également les dépendances de développement disponibles dans le projet.

### Configurer les variables d'environnement

Créer un fichier `.env` à partir du modèle fourni :

```powershell
Copy-Item .env.example .env
```

Exemple de configuration :

```env
MODEL_PROVIDER=gemini
MODEL_NAME=gemini-3.5-flash-lite
GEMINI_API_KEY=YOUR_API_KEY
MODEL_TIMEOUT=120
```

Pour utiliser Ollama, configurer le fournisseur et le modèle local, par exemple :

```env
MODEL_PROVIDER=ollama
MODEL_NAME=mistral
```

Les clés API doivent rester dans le fichier `.env` local et ne doivent jamais être ajoutées à Git.

## 8. Exécution

### Lancer l'agent

Selon le point d'entrée disponible dans la version installée :

```powershell
python agent.py
```

ou :

```powershell
python -m projetmcp
```

L'agent propose une interface interactive permettant de sélectionner les opérations d'analyse.

### Lancer les serveurs MCP indépendamment

Serveur réseau :

```powershell
python network_server.py
```

Serveur de journaux :

```powershell
python log_server.py
```

Les serveurs peuvent également être démarrés par le client MCP qui les utilise.

**Remarque :** les commandes correspondent aux points d'entrée du projet. Pour l'utilisation intégrée, privilégier le mode de lancement prévu par l'agent ou le client MCP.

## 9. Intégration avec Continue

Le projet peut être utilisé avec un client compatible MCP comme Continue.

L'exemple de configuration permet de déclarer les deux serveurs :

- `network-security`
- `logs-security`

Les chemins Python et les chemins des scripts doivent être adaptés à l'installation locale.

Les informations sensibles doivent être stockées dans le gestionnaire de secrets du client, jamais dans le fichier de configuration versionné.

## 10. Tests

Le projet utilise Pytest pour vérifier le comportement de ses composants.

Exécuter la suite de tests :

```powershell
pytest
```

Exécuter uniquement les tests d'intégration MCP :

```powershell
pytest -m integration
```

Les tests d'intégration peuvent démarrer les serveurs MCP et vérifier leur communication via STDIO.

## 11. Sécurité et limites

ProjetMCP est un projet académique et expérimental. Plusieurs limites doivent être prises en compte :

- Les résultats de scan réseau dépendent des permissions et de l'environnement d'exécution.
- La détection des connexions suspectes utilise des critères prédéfinis et n'est pas exhaustive.
- L'analyse des journaux dépend des formats reconnus par les expressions utilisées.
- Les outils réseau doivent être limités aux environnements autorisés.
- Les modèles de langage peuvent produire des interprétations incorrectes ; leurs recommandations doivent être vérifiées.
- Les arguments et les chemins de fichiers doivent être validés et restreints avant tout déploiement dans un environnement réel.

Ce projet ne constitue pas une solution de sécurité de production ni un système complet de détection et de prévention des intrusions.

## 12. Perspectives d'amélioration

Plusieurs évolutions peuvent enrichir le projet :

- Renforcer la validation des entrées et les contrôles d'accès.
- Ajouter une détection plus avancée des comportements suspects.
- Améliorer la gestion des erreurs et des réponses des serveurs MCP.
- Étendre les tests unitaires et d'intégration.
- Ajouter une interface Web de visualisation.
- Introduire une architecture de journalisation centralisée.
- Ajouter Docker et une chaîne CI/CD.
- Enrichir les analyses avec des mécanismes RAG et une base de connaissances de sécurité.

## 13. Contexte académique

Ce projet a été réalisé dans le cadre d'un travail académique autour de l'intelligence artificielle, du Model Context Protocol et de la cybersécurité.

Il permet d'expérimenter l'intégration de modèles de langage avec des outils spécialisés, ainsi que l'orchestration de plusieurs serveurs MCP dans une architecture modulaire.

---

**ProjetMCP — Connecting AI with Cybersecurity Tools.**
