import requests
import json
import subprocess
import sys
import os

# Avant :
OLLAMA_URL = "http://localhost:11434/api/generate"


MODEL = "mistral"

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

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
def run_network_tool(tool_name, args={}):
    """Appelle un outil du serveur réseau."""
    script = os.path.join(BASE_DIR, "network_server.py")
    payload = json.dumps({
        "jsonrpc": "2.0",
        "method": "tools/call",
        "params": {"name": tool_name, "arguments": args},
        "id": 1
    })
    proc = subprocess.run(
        [sys.executable, script],
        input=payload, capture_output=True, text=True, timeout=120
    )
    for line in proc.stdout.splitlines():
        try:
            data = json.loads(line)
            if "result" in data:
                return data["result"]
        except:
            continue
    return {}

def run_log_tool(tool_name, args={}):
    """Appelle un outil du serveur logs."""
    script = os.path.join(BASE_DIR, "log_server.py")
    payload = json.dumps({
        "jsonrpc": "2.0",
        "method": "tools/call",
        "params": {"name": tool_name, "arguments": args},
        "id": 1
    })
    proc = subprocess.run(
        [sys.executable, script],
        input=payload, capture_output=True, text=True, timeout=120
    )
    for line in proc.stdout.splitlines():
        try:
            data = json.loads(line)
            if "result" in data:
                return data["result"]
        except:
            continue
    return {}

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