import logging
import re

from pathlib import Path
from collections import Counter
from mcp.server.fastmcp import FastMCP

from projetmcp.config import DEFAULT_AUTH_LOG_PATH, load_settings

# =========================================================
# MCP LOG SECURITY SERVER
# Optimized for Continue + Ollama + Phi3
# Windows Compatible
# =========================================================

server = FastMCP(
    name="log-security"
)

# =========================================================
# LOGGING CONFIGURATION
# =========================================================

LOG_FILE = Path(__file__).parent / "log_security.log"

logging.basicConfig(
    level=getattr(logging, load_settings().log_level),
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.FileHandler(LOG_FILE, encoding="utf-8")
    ]
)

logger = logging.getLogger("log-security")

logger.info("Log Security MCP Server initialized")

# =========================================================
# SIMULATED AUTH LOG FILE
# =========================================================

SIMULATED_LOG = "auth_test.log"

# =========================================================
# CREATE TEST LOG FILE
# =========================================================

def ensure_log_exists():

    path = load_settings().auth_log_path

    if path.exists():
        return path

    if path != DEFAULT_AUTH_LOG_PATH:
        raise FileNotFoundError(f"Authentication log file not found: {path}")

    logger.info("Creating simulated auth log file")

    sample = """
May 9 10:01:23 server sshd[1234]: Failed password for root from 192.168.1.45 port 22 ssh2
May 9 10:01:25 server sshd[1235]: Failed password for admin from 192.168.1.45 port 22 ssh2
May 9 10:01:28 server sshd[1236]: Failed password for root from 192.168.1.45 port 22 ssh2
May 9 10:01:30 server sshd[1237]: Failed password for user from 192.168.1.45 port 22 ssh2
May 9 10:01:33 server sshd[1238]: Failed password for oracle from 192.168.1.45 port 22 ssh2
May 9 10:02:01 server sshd[1239]: Failed password for user from 10.0.0.23 port 22 ssh2
May 9 10:02:05 server sshd[1240]: Failed password for root from 10.0.0.23 port 22 ssh2
May 9 10:02:09 server sshd[1241]: Failed password for test from 10.0.0.23 port 22 ssh2
May 9 10:02:14 server sshd[1242]: Failed password for admin from 10.0.0.23 port 22 ssh2
May 9 10:02:19 server sshd[1243]: Failed password for guest from 10.0.0.23 port 22 ssh2
May 9 10:02:25 server sshd[1244]: Failed password for ubuntu from 10.0.0.23 port 22 ssh2
May 9 10:02:30 server sshd[1245]: Failed password for pi from 10.0.0.23 port 22 ssh2
May 9 10:02:35 server sshd[1246]: Failed password for root from 10.0.0.23 port 22 ssh2
May 9 10:03:11 server sshd[1247]: Accepted password for alice from 172.16.0.5 port 22 ssh2
May 9 10:03:45 server sshd[1248]: Failed password for root from 172.16.0.7 port 22 ssh2
May 9 10:03:47 server sshd[1249]: Failed password for admin from 172.16.0.7 port 22 ssh2
May 9 10:03:49 server sshd[1250]: Failed password for root from 172.16.0.7 port 22 ssh2
May 9 10:03:52 server sshd[1251]: Failed password for deploy from 172.16.0.7 port 22 ssh2
May 9 10:03:55 server sshd[1252]: Failed password for ftp from 172.16.0.7 port 22 ssh2
May 9 10:03:58 server sshd[1253]: Failed password for postgres from 172.16.0.7 port 22 ssh2
May 9 10:04:12 server sshd[1254]: Failed password for root from 192.168.1.45 port 22 ssh2
May 9 10:04:15 server sshd[1255]: Failed password for oracle from 192.168.1.45 port 22 ssh2
May 9 10:04:20 server sshd[1256]: Accepted password for bob from 192.168.0.10 port 22 ssh2
"""

    path.write_text(sample.strip(), encoding="utf-8")

    return path

# =========================================================
# READ LOG LINES
# =========================================================

def read_log_lines(n: int = 200):

    path = ensure_log_exists()

    lines = path.read_text(
        encoding="utf-8",
        errors="ignore"
    ).splitlines()

    return lines[-n:]

# =========================================================
# TOOL 1 - PARSE AUTH LOGS
# =========================================================

@server.tool(
    description="""
Read authentication logs and detect failed SSH logins.
"""
)
def parse_auth_logs(n_lines: int = 100) -> dict:

    logger.info(f"parse_auth_logs called n_lines={n_lines}")

    lines = read_log_lines(n_lines)

    pattern = re.compile(
        r"Failed password for (\S+) from ([\d.]+)"
    )

    failures = []

    for line in lines:

        match = pattern.search(line)

        if match:

            failures.append({
                "user": match.group(1),
                "ip": match.group(2),
                "line": line
            })

    return {
        "success": True,
        "lines_read": len(lines),
        "failed_attempts": len(failures),
        "details": failures
    }

# =========================================================
# TOOL 2 - DETECT BRUTEFORCE
# =========================================================

@server.tool(
    description="""
Detect brute-force attacks from repeated failed SSH attempts.
"""
)
def detect_bruteforce(threshold: int = 5) -> dict:

    logger.info(f"detect_bruteforce called threshold={threshold}")

    lines = read_log_lines(500)

    pattern = re.compile(
        r"Failed password.*from ([\d.]+)"
    )

    counts = Counter()

    for line in lines:

        match = pattern.search(line)

        if match:
            counts[match.group(1)] += 1

    suspects = {
        ip: count
        for ip, count in counts.items()
        if count >= threshold
    }

    return {
        "success": True,
        "threshold": threshold,
        "suspects": suspects,
        "total_suspects": len(suspects),
        "all_counts": dict(counts)
    }

# =========================================================
# TOOL 3 - FAILED USERS
# =========================================================

@server.tool(
    description="""
List users with failed login attempts.
"""
)
def get_failed_logins() -> dict:

    logger.info("get_failed_logins called")

    lines = read_log_lines(500)

    pattern = re.compile(
        r"Failed password for (\S+)"
    )

    counts = Counter()

    for line in lines:

        match = pattern.search(line)

        if match:
            counts[match.group(1)] += 1

    return {
        "success": True,
        "failed_users": dict(counts.most_common(10)),
        "total_unique_users": len(counts)
    }

# =========================================================
# TOOL 4 - SEARCH LOG PATTERN
# =========================================================

@server.tool(
    description="""
Search regex patterns inside authentication logs.
"""
)
def search_log_pattern(
    pattern: str,
    logfile: str = ""
) -> dict:

    logger.info(f"search_log_pattern called pattern={pattern}")

    path = (
        Path(logfile)
        if logfile and Path(logfile).exists()
        else ensure_log_exists()
    )

    try:

        regex = re.compile(
            pattern,
            re.IGNORECASE
        )

        matches = []

        for i, line in enumerate(
            path.read_text(
                encoding="utf-8",
                errors="ignore"
            ).splitlines(),
            1
        ):

            if regex.search(line):

                matches.append({
                    "line": i,
                    "content": line
                })

        return {
            "success": True,
            "pattern": pattern,
            "matches": matches[:50],
            "total_matches": len(matches)
        }

    except re.error as e:

        logger.error(f"Regex error: {e}")

        return {
            "success": False,
            "error": f"Invalid regex: {e}"
        }

# =========================================================
# TOOL 5 - LOG SECURITY SUMMARY
# =========================================================

@server.tool(
    description="""
Generate a complete authentication security summary.
"""
)
def log_security_summary() -> dict:

    logger.info("log_security_summary called")

    parsed_logs = parse_auth_logs(100)

    threshold = load_settings().log_summary_brute_force_threshold

    bruteforce = detect_bruteforce(threshold)

    failed_users = get_failed_logins()

    return {
        "success": True,
        "summary": {
            "parsed_logs": parsed_logs,
            "bruteforce_detection": bruteforce,
            "failed_users": failed_users
        }
    }

# =========================================================
# START MCP SERVER
# =========================================================

if __name__ == "__main__":

    logger.info("Starting MCP Log Security Server")

    server.run(transport="stdio")