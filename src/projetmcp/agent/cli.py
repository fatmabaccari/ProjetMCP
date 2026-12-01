import asyncio
import json
import logging
import os
import requests
import sys
from datetime import timedelta

from mcp import ClientSession, StdioServerParameters, stdio_client
from mcp.shared.exceptions import McpError

from projetmcp.config import SETTINGS_ENV_VARS, load_settings
from projetmcp.errors import (
    ConfigurationError,
    MCPToolError,
    ModelProviderError,
    OllamaError,
)

logger = logging.getLogger(__name__)

PACKAGE_ROOT = os.path.dirname(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
)


def ask_model(prompt):
    """Send a prompt to the configured model provider."""
    settings = load_settings()
    provider = settings.model_provider
    if provider != "ollama" and not settings.model_api_key:
        key_name = f"{provider.upper()}_API_KEY"
        raise ConfigurationError(
            f"{key_name} or MODEL_API_KEY must be configured for {provider}."
        )

    endpoint = settings.model_api_url
    headers = {}
    params = None
    if provider == "ollama":
        payload = {
            "model": settings.model_name,
            "messages": [{"role": "user", "content": prompt}],
            "stream": False,
        }
    elif provider == "gemini":
        endpoint = endpoint.format(model=settings.model_name)
        params = {"key": settings.model_api_key}
        payload = {"contents": [{"parts": [{"text": prompt}]}]}
    else:
        headers = {"Authorization": f"Bearer {settings.model_api_key}"}
        payload = {
            "model": settings.model_name,
            "messages": [{"role": "user", "content": prompt}],
        }

    try:
        request_options = {
            "json": payload,
            "timeout": settings.model_timeout,
        }
        if headers:
            request_options["headers"] = headers
        if params:
            request_options["params"] = params
        response = requests.post(endpoint, **request_options)
    except requests.Timeout as exc:
        error = (
            OllamaError
            if provider == "ollama"
            else ModelProviderError
        )
        raise error(
            f"{provider} n'a pas répondu dans le délai de {settings.model_timeout:g} s."
        ) from exc
    except requests.ConnectionError as exc:
        error = OllamaError if provider == "ollama" else ModelProviderError
        message = (
            "Ollama est inaccessible. Vérifiez que le service local est démarré."
            if provider == "ollama"
            else f"Le fournisseur de modèle {provider} est inaccessible."
        )
        raise error(message) from exc
    except requests.RequestException as exc:
        error = OllamaError if provider == "ollama" else ModelProviderError
        raise error(f"La requête vers {provider} a échoué.") from exc

    try:
        response.raise_for_status()
    except requests.HTTPError as exc:
        if response.status_code == 404:
            message = f"{provider} a répondu 404. Vérifiez l'URL et le modèle {settings.model_name!r}."
        else:
            message = f"{provider} a répondu avec le statut HTTP {response.status_code}."
        error = OllamaError if provider == "ollama" else ModelProviderError
        raise error(message) from exc

    try:
        data = response.json()
    except ValueError as exc:
        error = OllamaError if provider == "ollama" else ModelProviderError
        raise error(f"{provider} a renvoyé une réponse JSON invalide.") from exc

    if not isinstance(data, dict):
        response_text = None
    elif provider == "ollama":
        message = data.get("message")
        response_text = message.get("content") if isinstance(message, dict) else None
    elif provider == "gemini":
        candidates = data.get("candidates")
        parts = (
            candidates[0].get("content", {}).get("parts", [])
            if isinstance(candidates, list) and candidates
            else []
        )
        response_text = next(
            (
                part.get("text")
                for part in parts
                if isinstance(part, dict) and isinstance(part.get("text"), str)
            ),
            None,
        )
    else:
        choices = data.get("choices")
        message = (
            choices[0].get("message")
            if isinstance(choices, list) and choices
            else None
        )
        response_text = message.get("content") if isinstance(message, dict) else None

    if not isinstance(response_text, str):
        error = OllamaError if provider == "ollama" else ModelProviderError
        raise error(f"La réponse de {provider} ne contient pas de texte exploitable.")
    return response_text


def ask_ollama(prompt):
    """Backward-compatible alias for :func:`ask_model`."""
    return ask_model(prompt)


def _run_mcp_tool(module_name, tool_name, args):
    settings = load_settings()
    env = os.environ.copy()
    existing_pythonpath = env.get("PYTHONPATH")
    pythonpath = os.pathsep.join(
        path for path in (PACKAGE_ROOT, existing_pythonpath) if path
    )
    server_env = {
        name: os.environ[name]
        for name in SETTINGS_ENV_VARS
        if name in os.environ
    }
    server_params = StdioServerParameters(
        command=sys.executable,
        args=["-m", module_name],
        env={"PYTHONPATH": pythonpath, **server_env},
    )

    async def invoke_tool():
        async with stdio_client(server_params) as (read_stream, write_stream):
            async with ClientSession(
                read_stream,
                write_stream,
                read_timeout_seconds=timedelta(seconds=120),
            ) as session:
                await session.initialize()
                result = await session.call_tool(tool_name, arguments=args)
                if result.isError:
                    details = "; ".join(
                        item.text
                        for item in result.content
                        if hasattr(item, "text")
                    )
                    raise MCPToolError(
                        f"MCP tool {tool_name!r} failed: {details or 'unknown error'}"
                    )
                return result.model_dump(mode="json", exclude_none=True)

    try:
        return asyncio.run(invoke_tool())
    except (McpError, OSError, TimeoutError) as exc:
        raise MCPToolError(
            f"Unable to call MCP tool {tool_name!r}: {exc}"
        ) from exc
    except ExceptionGroup as exc:
        if not _is_transport_error_group(exc):
            raise
        raise MCPToolError(
            f"Unable to call MCP tool {tool_name!r}: {exc}"
        ) from exc


def _is_transport_error_group(error):
    return all(
        _is_transport_error_group(item)
        if isinstance(item, ExceptionGroup)
        else isinstance(item, (McpError, OSError, TimeoutError))
        for item in error.exceptions
    )


def run_network_tool(tool_name, args={}):
    """Appelle un outil du serveur réseau."""
    return _run_mcp_tool("projetmcp.servers.network", tool_name, args)


def run_log_tool(tool_name, args={}):
    """Appelle un outil du serveur logs."""
    return _run_mcp_tool("projetmcp.servers.logs", tool_name, args)


def scenario_bruteforce():
    threshold = load_settings().agent_brute_force_threshold
    print(f"\n[Outil] detect_bruteforce(threshold={threshold})...")
    result = run_log_tool("detect_bruteforce", {"threshold": threshold})
    context = f"Résultat de l'analyse des logs SSH : {json.dumps(result, ensure_ascii=False)}"
    prompt = f"""Tu es un expert en cybersécurité.
{context}
Analyse ces résultats et donne des recommandations claires en français."""
    return ask_model(prompt)


def scenario_ports():
    print("\n[Outil] scan_ports(host=127.0.0.1)...")
    result = run_network_tool("scan_ports", {"host": "127.0.0.1", "port_range": "1-10000"})
    context = f"Résultat du scan de ports : {json.dumps(result, ensure_ascii=False)}"
    prompt = f"""Tu es un expert en cybersécurité.
{context}
Analyse les ports ouverts et dis si c'est normal ou suspect, en français."""
    return ask_model(prompt)


def scenario_connexions():
    print("\n[Outil] check_connections()...")
    result = run_network_tool("check_connections", {})
    context = f"Connexions réseau actives : {json.dumps(result, ensure_ascii=False)}"
    prompt = f"""Tu es un expert en cybersécurité.
{context}
Y a-t-il des connexions suspectes ? Explique en français."""
    return ask_model(prompt)


def scenario_rapport():
    print("\n[Outils] Collecte des données pour le rapport...")
    threshold = load_settings().agent_brute_force_threshold
    logs = run_log_tool("detect_bruteforce", {"threshold": threshold})
    users = run_log_tool("get_failed_logins", {})
    stats = run_network_tool("get_network_stats", {})
    context = f"""
Tentatives de force brute : {json.dumps(logs, ensure_ascii=False)}
Utilisateurs avec échecs : {json.dumps(users, ensure_ascii=False)}
Statistiques réseau      : {json.dumps(stats, ensure_ascii=False)}
"""
    prompt = f"""Tu es un expert en cybersécurité. Génère un rapport de sécurité complet en français basé sur ces données :
{context}
Le rapport doit inclure : résumé, menaces détectées, recommandations."""
    return ask_model(prompt)


def _display_scenario(scenario):
    try:
        print(scenario())
    except (
        ConfigurationError,
        MCPToolError,
        ModelProviderError,
        OSError,
        TimeoutError,
    ) as exc:
        logger.error("Le scénario a échoué : %s", exc)
        print(f"Erreur : {exc}")


def main():
    try:
        settings = load_settings()
    except ConfigurationError as exc:
        print(f"Configuration invalide : {exc}", file=sys.stderr)
        return 2

    logging.basicConfig(
        level=getattr(logging, settings.log_level),
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )

    print("=" * 50)
    print(
        f"   Agent IA Cyberdéfense - MCP + {settings.model_provider}/{settings.model_name}"
    )
    print("=" * 50)
    print("\nScénarios disponibles :")
    print("  1 - Analyser les logs SSH (force brute)")
    print("  2 - Scanner les ports locaux")
    print("  3 - Vérifier les connexions suspectes")
    print("  4 - Générer un rapport de sécurité complet")
    print("  q - Quitter\n")

    while True:
        choix = input("Votre choix > ").strip().lower()

        if choix == 'q':
            print("Au revoir !")
            break
        elif choix == '1':
            print("\nAgent > Analyse des logs SSH en cours...")
            _display_scenario(scenario_bruteforce)
        elif choix == '2':
            print("\nAgent > Scan des ports en cours...")
            _display_scenario(scenario_ports)
        elif choix == '3':
            print("\nAgent > Vérification des connexions...")
            _display_scenario(scenario_connexions)
        elif choix == '4':
            print("\nAgent > Génération du rapport...")
            _display_scenario(scenario_rapport)
        else:
            print("Choix invalide. Tapez 1, 2, 3, 4 ou q.")
        print()

if __name__ == "__main__":
    main()