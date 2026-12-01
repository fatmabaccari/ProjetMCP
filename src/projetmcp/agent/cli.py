import asyncio
import requests
import json
import sys
import os
from datetime import timedelta

from mcp import ClientSession, StdioServerParameters, stdio_client

# Avant :
OLLAMA_URL = "http://localhost:11434/api/generate"


MODEL = "mistral"

PACKAGE_ROOT = os.path.dirname(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
)

def ask_ollama(prompt):
    try:
        response = requests.post(
            "http://localhost:11434/api/chat",
            json={
                "model": MODEL,
                "messages": [{"role": "user", "content": prompt}],
                "stream": False
            },
            timeout=120
        )
        data = response.json()
        return data["message"]["content"]
    except Exception as e:
        return f"Erreur Ollama : {e}"
def _run_mcp_tool(module_name, tool_name, args):
    env = os.environ.copy()
    existing_pythonpath = env.get("PYTHONPATH")
    pythonpath = os.pathsep.join(
        path for path in (PACKAGE_ROOT, existing_pythonpath) if path
    )
    server_params = StdioServerParameters(
        command=sys.executable,
        args=["-m", module_name],
        env={"PYTHONPATH": pythonpath},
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
                    raise RuntimeError(
                        f"MCP tool {tool_name!r} failed: {details or 'unknown error'}"
                    )
                return result.model_dump(mode="json", exclude_none=True)

    return asyncio.run(invoke_tool())

def run_network_tool(tool_name, args={}):
    """Appelle un outil du serveur réseau."""
    return _run_mcp_tool("projetmcp.servers.network", tool_name, args)

def run_log_tool(tool_name, args={}):
    """Appelle un outil du serveur logs."""
    return _run_mcp_tool("projetmcp.servers.logs", tool_name, args)

def scenario_bruteforce():
    print("\n[Outil] detect_bruteforce(threshold=3)...")
    result = run_log_tool("detect_bruteforce", {"threshold": 3})
    context = f"Résultat de l'analyse des logs SSH : {json.dumps(result, ensure_ascii=False)}"
    prompt = f"""Tu es un expert en cybersécurité.
{context}
Analyse ces résultats et donne des recommandations claires en français."""
    return ask_ollama(prompt)

def scenario_ports():
    print("\n[Outil] scan_ports(host=127.0.0.1)...")
    result = run_network_tool("scan_ports", {"host": "127.0.0.1", "port_range": "1-10000"})
    context = f"Résultat du scan de ports : {json.dumps(result, ensure_ascii=False)}"
    prompt = f"""Tu es un expert en cybersécurité.
{context}
Analyse les ports ouverts et dis si c'est normal ou suspect, en français."""
    return ask_ollama(prompt)

def scenario_connexions():
    print("\n[Outil] check_connections()...")
    result = run_network_tool("check_connections", {})
    context = f"Connexions réseau actives : {json.dumps(result, ensure_ascii=False)}"
    prompt = f"""Tu es un expert en cybersécurité.
{context}
Y a-t-il des connexions suspectes ? Explique en français."""
    return ask_ollama(prompt)

def scenario_rapport():
    print("\n[Outils] Collecte des données pour le rapport...")
    logs    = run_log_tool("detect_bruteforce", {"threshold": 3})
    users   = run_log_tool("get_failed_logins", {})
    stats   = run_network_tool("get_network_stats", {})
    context = f"""
Tentatives de force brute : {json.dumps(logs, ensure_ascii=False)}
Utilisateurs avec échecs : {json.dumps(users, ensure_ascii=False)}
Statistiques réseau      : {json.dumps(stats, ensure_ascii=False)}
"""
    prompt = f"""Tu es un expert en cybersécurité. Génère un rapport de sécurité complet en français basé sur ces données :
{context}
Le rapport doit inclure : résumé, menaces détectées, recommandations."""
    return ask_ollama(prompt)

def main():
    print("=" * 50)
    print("   Agent IA Cyberdéfense - MCP + Ollama/Mistral")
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
            print(scenario_bruteforce())
        elif choix == '2':
            print("\nAgent > Scan des ports en cours...")
            print(scenario_ports())
        elif choix == '3':
            print("\nAgent > Vérification des connexions...")
            print(scenario_connexions())
        elif choix == '4':
            print("\nAgent > Génération du rapport...")
            print(scenario_rapport())
        else:
            print("Choix invalide. Tapez 1, 2, 3, 4 ou q.")
        print()

if __name__ == "__main__":
    main()