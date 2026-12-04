# Audit du projet ProjetMCP

## Résumé de la découverte

- Projet Python 3.11.9, distribué sous forme de package `src/` avec un script console `projetmcp`.
- Type : agent CLI de cybersécurité démonstrative et ensemble de deux serveurs MCP stdio.
- Gestionnaire de dépendances : `setuptools`/PEP 621 dans `pyproject.toml`; aucune dépendance de développement ni verrouillage `uv`/Poetry/Pipenv.
- Framework principal : FastMCP (`mcp.server.fastmcp`); HTTP sortant via `requests`; collecte locale via `psutil`.
- Points d'entrée : `projetmcp.agent.cli:main`, `python -m projetmcp`, `python agent.py`, `python -m projetmcp.servers.network`, `python -m projetmcp.servers.logs`.
- Structure : `src/projetmcp/agent`, `src/projetmcp/servers`, `src/projetmcp/config.py`, tests unitaires/caractérisation sous `tests/`.
- Configuration : `.env` chargé depuis la racine, modèle Ollama/Gemini/Mistral sélectionné par variables d'environnement.
- Tests : 31 tests réussis, 6 sous-tests réussis; couverture mesurée à 85 % pour le package. Un avertissement provient d'`anyio`/pytest.
- Lint, typage, pre-commit, verrouillage de dépendances et pipeline CI : non détectés.
- Git : dépôt initialisé sur la branche `refactor/version-2`, avec modifications locales existantes sur les configs, README, sources et tests.
- État ambigu : `.continue/config.yaml` est un fichier local non suivi contenant un chemin absolu Windows; son rôle doit rester local et ne doit pas être figé dans le dépôt.

## 1. Architecture actuelle

```mermaid
flowchart LR
    U[Utilisateur CLI] --> A[Agent projetmcp]
    A -->|stdio JSON-RPC MCP| LN[Serveur logs]
    A -->|stdio JSON-RPC MCP| NW[Serveur réseau]
    LN --> AF[(Fichier journal SSH)]
    LN --> LF[Journal log_security.log]
    NW --> PS[psutil]
    NW --> SO[Socket TCP]
    NW --> PING[Commande ping]
    NW --> NL[network_mcp.log]
    A -->|HTTPS POST| O[Ollama]
    A -->|HTTPS POST| G[Gemini]
    A -->|HTTPS POST| M[Mistral]
    C[Clients MCP: mcporter / Continue / OpenClaw] --> LN
    C[Clients MCP: mcporter / Continue / OpenClaw] --> NW
```

### Flux principaux

1. `main()` charge les paramètres centralisés, configure le logging puis présente un menu interactif.
2. Les scénarios 1/4 interrogent le serveur logs via un processus MCP stdio; les scénarios 2/3 interrogent le serveur réseau.
3. Le serveur logs lit un journal local ou crée un fichier d'exemple; il extrait les échecs SSH avec des expressions régulières.
4. Le serveur réseau ouvre des sockets TCP, lance `ping`, lit les connexions établies et les compteurs réseau via `psutil`.
5. L'agent agrège les données au format JSON, construit un prompt puis appelle un fournisseur de modèle configuré.
6. Les lanceurs historiques `agent.py`, `log_server.py` et `network_server.py` redirigent vers le package `src/projetmcp`.

## 2. Problèmes

### Critique

#### Aucune

### Majeur

#### M1 — La lecture de fichier arbitraire est exposée par l'outil MCP `search_log_pattern`

- **Fichier:ligne** : `src/projetmcp/servers/logs.py:231-252`
- **Explication** : `logfile` accepte tout chemin existant; l'outil lit son contenu intégral puis renvoie jusqu'à 50 lignes correspondant à une expression régulière fournie par l'appelant.
- **Risque** : un client MCP peut lire hors du périmètre prévu les secrets ou données privées présents sur l'hôte, selon les permissions du processus.
- **Correctif proposé** : restreindre les chemins à un répertoire autorisé, rejeter les chemins absolus ou utiliser une valeur explicite représentant le journal configuré; documenter et tester cette politique.

#### M2 — Un scan réseau arbitraire est exposable sans garde ni limites fortes

- **Fichier:ligne** : `src/projetmcp/servers/network.py:87-169`
- **Explication** : `scan_ports` accepte un hôte externe quelconque et une plage de ports pouvant atteindre 65 535 ports. Aucun délai global, aucun plafond cohérent, aucune autorisation/allowlist.
- **Risque** : usage abusif ou scan involontaire de ressources non autorisées; consommation élevée de sockets et de temps.
- **Correctif proposé** : valider l'hôte, plafonner la plage, imposer une liste d'hôtes autorisés pour les profils non démo et rendre le timeout configurable.

#### M3 — Les arguments numériques ne sont pas tous bornés

- **Fichier:ligne** : `src/projetmcp/servers/logs.py:112-116`, `src/projetmcp/servers/logs.py:152-160`, `src/projetmcp/servers/logs.py:192-202`
- **Explication** : `n_lines` accepte les valeurs négatives ou arbitrairement grandes, `threshold` peut être négatif ou nul, et les données peuvent être très volumineuses.
- **Risque** : résultats inattendus, consommation mémoire, contournement des règles de détection ou comportement indéterminé.
- **Correctif proposé** : valider avec des bornes explicites les tailles de fenêtre et les seuils; retourner une erreur MCP structurée si les valeurs sont invalides.

#### M4 — Les expressions régulières utilisateur peuvent provoquer une dégradation de service

- **Fichier:ligne** : `src/projetmcp/servers/logs.py:245-248`
- **Explication** : `search_log_pattern` compile et exécute directement une regex fournie par l'utilisateur sur toutes les lignes du fichier.
- **Risque** : expression coûteuse ou backtracking excessif bloquant le processus stdio.
- **Correctif proposé** : limiter la taille du motif, utiliser une regex sûre ou borner l'opération via timeout/threading; au minimum interdire les motifs manifestement excessifs et tester les cas limites.

#### M5 — Gestion locale fragile des chemins et du répertoire courant

- **Fichier:ligne** : `src/projetmcp/config.py:14`, `src/projetmcp/servers/logs.py:48-90`, `src/projetmcp/servers/network.py:28`
- **Explication** : les chemins `auth_test.log` et `network_mcp.log` sont relatifs au répertoire courant; une exécution depuis un autre répertoire peut lire ou créer les fichiers au mauvais endroit.
- **Risque** : comportements incohérents selon le lanceur, fichiers de démonstration ou journaux écrits là où l'utilisateur ne le souhaite pas.
- **Correctif proposé** : résoudre les fichiers locaux depuis une racine applicative définie ou depuis une configuration absolue; garder les fichiers temporaires hors du package.

#### M6 — Aucun contrôle des entrées hôte utilisé par les outils réseau

- **Fichier:ligne** : `src/projetmcp/servers/network.py:87-101`, `src/projetmcp/servers/network.py:190-205`
- **Explication** : `host` n'est ni validé comme IPv4/IPv6/hostname autorisé ni limité en taille. `ping_host` transmet la valeur à un processus externe.
- **Risque** : options ambiguës du programme `ping`, noms DNS inattendus et poursuite de l'action vers des ressources non prévues.
- **Correctif proposé** : parser les adresses avec `ipaddress`/validation de nom DNS stricte, rejeter les préfixes/options et encadrer `count` et le timeout.

### Mineur

#### m1 — Défauts mutables dans les wrappers d'appel MCP

- **Fichier:ligne** : `src/projetmcp/agent/cli.py:202-208`
- **Explication** : `run_network_tool` et `run_log_tool` utilisent `args={}` comme valeur par défaut.
- **Risque** : défaut partagé même si aucune mutation n'a lieu actuellement; modèle fragile et risque latent lors d'évolutions.
- **Correctif proposé** : utiliser `args=None`, puis initialiser un dictionnaire vide dans la fonction.

#### m2 — Exceptions trop larges masquent les erreurs et freinent le diagnostic

- **Fichier:ligne** : `src/projetmcp/servers/network.py:110`, `src/projetmcp/servers/network.py:168`, `src/projetmcp/servers/network.py:234-236`, `src/projetmcp/servers/network.py:288-288`, `src/projetmcp/servers/network.py:317-319`, `src/projetmcp/servers/network.py:351-353`
- **Explication** : plusieurs blocs capturent `Exception` ou retournent directement `str(e)`, sans types ni contexte stable.
- **Risque** : incidents difficiles à diagnostiquer, erreurs internes potentiellement exposées, traitement des erreurs incohérent.
- **Correctif proposé** : définir les exceptions attendues (socket, subprocess, psutil, I/O), logger sans données sensibles et retourner une réponse structurée.

#### m3 — Formatage de logging et duplication dans les serveurs

- **Fichier:ligne** : `src/projetmcp/servers/logs.py:116`, `src/projetmcp/servers/logs.py:156`, `src/projetmcp/servers/logs.py:198`, `src/projetmcp/servers/logs.py:235`, `src/projetmcp/servers/logs.py:276`
- **Explication** : chaînes f-string au lieu de paramètres structurés, fichiers séparés avec configuration globale, validation dupliquée.
- **Risque** : moins de recherche/filtrage fiable, risques de changement de niveau ou de gestionnaire selon les modules.
- **Correctif proposé** : utiliser `logger.info("...", value)` et centraliser la configuration/logging si nécessaire.

#### m4 — Connexions ouvertes sans context manager au scan TCP

- **Fichier:ligne** : `src/projetmcp/servers/network.py:145-166`
- **Explication** : le socket est fermé explicitement après `connect_ex`; une exception entre temps peut contourner `sock.close()`.
- **Risque** : fuite de descripteurs pour des erreurs récurrentes.
- **Correctif proposé** : utiliser `with socket.socket(...) as sock` ou essayer/finally.

#### m5 — Configuration locale contenant un chemin absolu Windows

- **Fichier:ligne** : `.continue/config.yaml:23`, `.continue/config.yaml:28`
- **Explication** : le fichier non suivi contient `C:\Users\Fatma BACCARI\...`; il ne constitue pas une configuration portable.
- **Risque** : copie sur une autre machine impossible sans adaptation et exposition inutile du nom d'utilisateur/localisation.
- **Correctif proposé** : laisser uniquement des exemples suivis utilisant `python`, `uv run` ou une résolution relative vérifiée.

#### m6 — Documentation incomplète sur les chemins, scripts et licence

- **Fichier:ligne** : `README.md:41-60`, `README.md:88-119`
- **Explication** : le README décrit l'ancien contenu du projet mais indique que certains éléments sont manquants, les commandes ne passent pas toutes par le script installé, et aucune licence n'est définie.
- **Risque** : installation ou exécution divergentes entre machines; ambiguïté juridique.
- **Correctif proposé** : documenter `pyproject.toml`, ajouter des scripts standardisés, `.env.example`, licence et étapes vérifiables.

#### m7 — Dépendances de développement absentes du manifeste

- **Fichier:ligne** : `pyproject.toml:1-22`
- **Explication** : pytest et coverage sont utilisés mais ne sont déclarés ni comme dépendances de développement ni dans des groupes optionnels.
- **Risque** : environnement de test non reproductible sur une installation neuve.
- **Correctif proposé** : ajouter un groupe d'outils de développement explicite ou adopter un gestionnaire de projet déclarant dev/test séparément.

## 3. Analyse par axe

| Axe | Note | Justification |
|---|---:|---|
| Lisibilité et conventions du langage | **7/10** | Code majoritairement lisible, typage dataclass présent, fonctions nommées clairement. Les sections décoratives, f-strings de logging, exceptions larges et styles incohérents réduisent la qualité. |
| Conception | **6/10** | Séparation raisonnable entre agent, serveurs, configuration et erreurs; compatibilité rétroactive assurée par lanceurs. Le menu/agent reste volumineux, les outils mélangeant I/O et présentation, et plusieurs résumés réappellent directement d'autres outils. |
| Gestion des erreurs, logging, robustesse | **6/10** | Types d'erreurs dédiés, exceptions HTTP/MCP couvrent plusieurs cas, timeout Ollama configuré. Couverture inégale des I/O, exceptions larges, chemins relatifs et validations numériques insuffisantes. |
| Sécurité | **5/10** | Pas de secret réel détecté dans les fichiers suivis, `.env` est ignoré et les clés API ne sont pas commitées. Risques majeurs : lecture de chemins arbitraires, scan réseau ouvert, regex utilisateur, hôte non validé et chemin local absolu restant dans une config non suivie. |
| Performance et complexité | **7/10** | Le scan limite les grandes plages aux ports connus et les logs lisent seulement les dernières lignes. Les risques sont surtout un scan externe jusqu'à 65 535 ports, des regex potentiellement coûteuses et aucune limite globale sur certaines entrées. |
| Configuration et portabilité | **6/10** | Bonne centralisation des paramètres et de nombreuses valeurs sont validées. `pyproject.toml` manque de groupes dev/lock, plusieurs chemins dépendent du CWD et `.continue/config.yaml` contient un chemin Windows absolu. |
| Tests | **8/10** | 31 tests réussis avec 85 % de couverture totale; scénarios, fournisseurs, outils réseau/logs et intégration MCP sont représentés. Cas limites sécurité, chemins arbitraires, erreurs réseau, subprocessus et bornes restent insuffisamment testés. |
| Documentation | **7/10** | README substantiel et `pyproject.toml` explique les scripts, mais le README annonce des fonctionnalités manquantes et il manque ARCHITECTURE.md, CONTRIBUTING.md, SECURITY.md, CHANGELOG.md et licence. |
| Industrialisation | **4/10** | Package installable, pytest configuré et `.gitignore` raisonnable. Absence de CI, lint, formatage, typage, pre-commit, couverture minimale imposée, analyse CVE/SAST et verrouillage reproductible. |

## 4. Résultats vérifiables observés

- Suite complète : `31 passed`, `6 subtests passed`.
- Couverture globale package : `85 %`.
- Modules les plus faibles : `src/projetmcp/servers/network.py` à 75 %, `src/projetmcp/__main__.py` à 0 %.
- `python -m pip check` : aucune dépendance cassée.
- Une alerte pytest : `PytestRemovedIn10Warning` issue d'`anyio`, pas du projet directement.
- Aucun workflow `.github/workflows` ou configuration CI détecté.
- Aucune licence détectée.

## 5. Quick wins

1. Ajouter `args: dict | None = None` aux wrappers MCP et supprimer les défauts mutables.
2. Valider `n_lines`, `threshold`, `count`, les plages de ports et les hôtes avant tout I/O ou subprocess.
3. Réduire `search_log_pattern` au journal configuré et interdire les chemins arbitraires.
4. Remplacer `except Exception` par les exceptions attendues et journaliser avec des paramètres nommés.
5. Utiliser un context manager pour les sockets et centraliser les chemins relatifs.
6. Ajouter `[project.optional-dependencies]` pour `test`/`dev`, puis définir les commandes pytest/ruff/mypy.
7. Ajouter un seuil de couverture CI à au moins 80 % sur le package métier.
8. Retirer ou isoler les chemins absolus locaux de `.continue/config.yaml`.

## 6. Chantiers de fond

- Introduire une politique d'autorisation explicite pour les outils réseau et journaux, séparée des paramètres de démonstration.
- Séparer les ports/processeurs I/O, les règles métier et la présentation CLI pour réduire le couplage.
- Rendre le transport MCP plus robuste avec validation Pydantic/FastMCP, tailles maximales et erreurs standardisées.
- Mettre en place lint/format/type-check/pre-commit et pipeline CI multi-plateforme.
- Ajouter verrouillage reproductible ou export complet des dépendances avec audit de vulnérabilités.
- Compléter les tests de caractérisation hors réseau réel, puis ajouter des tests d'intégration isolés pour les fournisseurs.
- Finaliser README, architecture, contribution, sécurité, changelog et licence.
