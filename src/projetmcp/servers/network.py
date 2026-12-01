import socket
import subprocess
import platform
import psutil
import logging
import sys

from datetime import datetime
from mcp.server.fastmcp import FastMCP

from projetmcp.config import load_settings

# =========================================================
# MCP NETWORK SECURITY SERVER
# Network diagnostic tools exposed over MCP (stdio transport).
# Compatible with any MCP client (Continue, custom agents...).
# Use only on machines and networks you are authorized to test.
# =========================================================

# =========================================================
# LOGGING
# =========================================================

logging.basicConfig(
    level=getattr(logging, load_settings().log_level),
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.FileHandler("network_mcp.log"),
        logging.StreamHandler()
    ]
)

logger = logging.getLogger("network-security")

# =========================================================
# MCP SERVER
# =========================================================

server = FastMCP(
    name="network-security"
)

# =========================================================
# COMMON PORTS
# =========================================================

COMMON_PORTS = {
    20: "FTP-DATA",
    21: "FTP",
    22: "SSH",
    23: "TELNET",
    25: "SMTP",
    53: "DNS",
    67: "DHCP",
    68: "DHCP",
    69: "TFTP",
    80: "HTTP",
    110: "POP3",
    123: "NTP",
    135: "MSRPC",
    137: "NETBIOS",
    138: "NETBIOS",
    139: "NETBIOS",
    143: "IMAP",
    161: "SNMP",
    389: "LDAP",
    443: "HTTPS",
    445: "SMB",
    465: "SMTPS",
    587: "SMTP",
    993: "IMAPS",
    995: "POP3S",
    1433: "MSSQL",
    1521: "ORACLE",
    3306: "MYSQL",
    3389: "RDP",
    5432: "POSTGRESQL",
    5678: "N8N",
    5900: "VNC",
    6379: "REDIS",
    8080: "HTTP-ALT",
    8443: "HTTPS-ALT",
    9200: "ELASTICSEARCH",
    11434: "OLLAMA"
}

# =========================================================
# TOOL 1 - PORT SCANNER
# =========================================================

@server.tool(
    description="""
Windows/Linux TCP port scanner.
Lightweight alternative to nmap.
"""
)
def scan_ports(
    host: str,
    port_range: str = "1-1024"
) -> dict:
    logger.info("MCP server scan_ports")
    logger.info(f"scan_ports called host={host} range={port_range}")

    try:
        start_port, end_port = map(
            int,
            port_range.split("-")
        )

    except Exception:

        logger.error("Invalid port range")

        return {
            "success": False,
            "error": "Invalid port range format"
        }

    if start_port < 1 or end_port > 65535:

        logger.error("Port range out of bounds")

        return {
            "success": False,
            "error": "Ports must be between 1 and 65535"
        }

    open_ports = []

    for port in range(start_port, end_port + 1):

        # Optimization for large scans
        if (end_port - start_port) > 200:
            if port not in COMMON_PORTS:
                continue

        try:

            sock = socket.socket(
                socket.AF_INET,
                socket.SOCK_STREAM
            )

            sock.settimeout(0.3)

            result = sock.connect_ex(
                (host, port)
            )

            if result == 0:

                service = COMMON_PORTS.get(
                    port,
                    "UNKNOWN"
                )

                open_ports.append({
                    "port": port,
                    "service": service
                })

                logger.info(
                    f"OPEN {host}:{port} ({service})"
                )

            sock.close()

        except Exception:
            continue

    logger.info(
        f"Scan completed - {len(open_ports)} open ports"
    )

    return {
        "success": True,
        "host": host,
        "open_ports_count": len(open_ports),
        "open_ports": open_ports,
        "scan_time": datetime.now().isoformat()
    }

# =========================================================
# TOOL 2 - PING HOST
# =========================================================

@server.tool(
    description="""
Ping a host.
"""
)
def ping_host(
    host: str,
    count: int = 4
) -> dict:

    logger.info(f"ping_host called host={host}")

    system_name = platform.system().lower()

    parameter = "-n" if system_name == "windows" else "-c"

    try:

        result = subprocess.run(
            ["ping", parameter, str(count), host],
            capture_output=True,
            text=True,
            timeout=15
        )

        reachable = result.returncode == 0

        logger.info(
            f"Ping result host={host} reachable={reachable}"
        )

        return {
            "success": True,
            "host": host,
            "reachable": reachable,
            "scan_time": datetime.now().isoformat()
        }

    except subprocess.TimeoutExpired:

        logger.error("Ping timeout")

        return {
            "success": False,
            "error": "Ping timeout"
        }

    except Exception as e:

        logger.error(str(e))

        return {
            "success": False,
            "error": str(e)
        }

# =========================================================
# TOOL 3 - ACTIVE CONNECTIONS
# =========================================================

@server.tool(
    description="""
List active established connections.
"""
)
def check_connections() -> dict:

    logger.info("check_connections called")

    suspicious_ports = {
        4444,
        5555,
        6666,
        1337,
        31337
    }

    connections = []

    try:

        for conn in psutil.net_connections(kind="inet"):

            if conn.status != "ESTABLISHED":
                continue

            if not conn.raddr:
                continue

            remote_port = conn.raddr.port

            suspicious = remote_port in suspicious_ports

            try:

                process_name = (
                    psutil.Process(conn.pid).name()
                    if conn.pid
                    else "UNKNOWN"
                )

            except Exception:

                process_name = "UNKNOWN"

            connections.append({

                "local":
                    f"{conn.laddr.ip}:{conn.laddr.port}",

                "remote":
                    f"{conn.raddr.ip}:{conn.raddr.port}",

                "process":
                    process_name,

                "suspicious":
                    suspicious
            })

        logger.info(
            f"{len(connections)} active connections"
        )

        return {
            "success": True,
            "connections_count": len(connections),
            "connections": connections
        }

    except Exception as e:

        logger.error(str(e))

        return {
            "success": False,
            "error": str(e)
        }

# =========================================================
# TOOL 4 - NETWORK STATS
# =========================================================

@server.tool(
    description="""
Return network statistics.
"""
)
def get_network_stats() -> dict:

    logger.info("get_network_stats called")

    try:

        stats = psutil.net_io_counters()

        return {
            "success": True,
            "bytes_sent": stats.bytes_sent,
            "bytes_received": stats.bytes_recv,
            "packets_sent": stats.packets_sent,
            "packets_received": stats.packets_recv
        }

    except Exception as e:

        logger.error(str(e))

        return {
            "success": False,
            "error": str(e)
        }

# =========================================================
# TOOL 5 - SECURITY SUMMARY
# =========================================================

@server.tool(
    description="""
Generate localhost security summary.
"""
)
def network_security_summary() -> dict:

    logger.info("network_security_summary called")

    localhost_scan = scan_ports(
        "127.0.0.1",
        "1-1024"
    )

    active_connections = check_connections()

    statistics = get_network_stats()

    return {
        "success": True,
        "localhost_scan": localhost_scan,
        "active_connections": active_connections,
        "network_statistics": statistics,
        "summary_time": datetime.now().isoformat()
    }

# =========================================================
# START SERVER
# =========================================================

if __name__ == "__main__":

    print("[+] MCP Network Security Server Started", file=sys.stderr)

    logger.info("MCP server started")

    server.run(
        transport="stdio"
    )