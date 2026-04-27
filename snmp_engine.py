"""
SNMP query engine — wraps puresnmp (async) behind a synchronous API.
Returns plain Python dicts/lists; raises SNMPError on failure.
"""

import asyncio
import functools
from puresnmp import Client, PyWrapper
from puresnmp.credentials import V2C
from puresnmp.types import TimeTicks
from puresnmp.transport import send_udp
from puresnmp.exc import Timeout as PuresnmpTimeout

# ---------------------------------------------------------------------------
# Well-known OIDs
# ---------------------------------------------------------------------------
COMMON_OIDS = {
    "sysDescr":    "1.3.6.1.2.1.1.1.0",
    "sysObjectID": "1.3.6.1.2.1.1.2.0",
    "sysUpTime":   "1.3.6.1.2.1.1.3.0",
    "sysContact":  "1.3.6.1.2.1.1.4.0",
    "sysName":     "1.3.6.1.2.1.1.5.0",
    "sysLocation": "1.3.6.1.2.1.1.6.0",
    "ifTable":     "1.3.6.1.2.1.2.2",
    "ipAddrTable": "1.3.6.1.2.1.4.20",
}

SYSTEM_GROUP_OIDS = [
    "sysName", "sysDescr", "sysUpTime",
    "sysContact", "sysLocation", "sysObjectID",
]


# ---------------------------------------------------------------------------
# Exceptions
# ---------------------------------------------------------------------------
class SNMPError(Exception):
    pass

class SNMPTimeout(SNMPError):
    pass

class SNMPNoResponse(SNMPError):
    pass


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _resolve_oid(oid: str) -> str:
    return COMMON_OIDS.get(oid, oid)


def _format_value(value) -> str:
    if isinstance(value, TimeTicks):
        cs = value.value  # centiseconds
        total_seconds = cs // 100
        days, rem = divmod(total_seconds, 86400)
        hours, rem = divmod(rem, 3600)
        minutes, seconds = divmod(rem, 60)
        return f"{days}d {hours:02d}:{minutes:02d}:{seconds:02d}"
    if isinstance(value, bytes):
        try:
            return value.decode("utf-8").strip()
        except UnicodeDecodeError:
            return value.hex()
    return str(value)


def _make_client(host: str, community: str, port: int, timeout: int) -> PyWrapper:
    sender = functools.partial(send_udp, timeout=timeout)
    raw_client = Client(host, V2C(community), port=port, sender=sender)
    return PyWrapper(raw_client)


def _run(coro):
    """Run an async coroutine from synchronous code."""
    return asyncio.run(coro)


# ---------------------------------------------------------------------------
# Public synchronous API
# ---------------------------------------------------------------------------
def snmp_get(
    host: str,
    oid: str,
    community: str = "public",
    port: int = 161,
    timeout: int = 2,
) -> str:
    """Perform a single SNMP GET. Returns value string or raises SNMPError."""
    resolved = _resolve_oid(oid)
    client = _make_client(host, community, port, timeout)
    try:
        value = _run(client.get(resolved))
        return _format_value(value)
    except (PuresnmpTimeout, asyncio.TimeoutError, TimeoutError):
        raise SNMPTimeout(f"Timeout reaching {host}")
    except Exception as exc:
        raise SNMPError(f"SNMP GET failed ({host}, {oid}): {exc}") from exc


def snmp_get_multi(
    host: str,
    oids: list,
    community: str = "public",
    port: int = 161,
    timeout: int = 2,
) -> dict:
    """Perform SNMP GET for multiple OIDs. Returns {oid_name: value_str}."""
    results = {}
    for oid in oids:
        try:
            results[oid] = snmp_get(host, oid, community=community, port=port, timeout=timeout)
        except SNMPTimeout:
            raise
        except SNMPError:
            results[oid] = "N/A"
    return results


def snmp_walk(
    host: str,
    oid: str,
    community: str = "public",
    port: int = 161,
    timeout: int = 2,
) -> list:
    """Perform SNMP WALK. Returns [(oid_str, value_str), ...]."""
    resolved = _resolve_oid(oid)
    client = _make_client(host, community, port, timeout)

    async def _walk():
        results = []
        async for oid_result, value in client.walk(resolved):
            results.append((str(oid_result), _format_value(value)))
        return results

    try:
        return _run(_walk())
    except (PuresnmpTimeout, asyncio.TimeoutError, TimeoutError):
        raise SNMPTimeout(f"Timeout reaching {host}")
    except Exception as exc:
        raise SNMPError(f"SNMP WALK failed ({host}, {oid}): {exc}") from exc


def get_system_info(
    host: str,
    community: str = "public",
    port: int = 161,
    timeout: int = 2,
) -> dict:
    """Fetch all system-group OIDs. Returns dict with human-readable keys."""
    return snmp_get_multi(
        host, SYSTEM_GROUP_OIDS,
        community=community, port=port, timeout=timeout,
    )


def get_interfaces(
    host: str,
    community: str = "public",
    port: int = 161,
    timeout: int = 2,
) -> list:
    """Walk ifTable. Returns list of interface dicts."""
    rows = snmp_walk(host, "ifTable", community=community, port=port, timeout=timeout)

    IF_COLS = {
        "1": "index",  "2": "descr",        "3": "type",
        "4": "mtu",    "5": "speed",         "6": "phys_addr",
        "7": "admin_status",                  "8": "oper_status",
    }
    STATUS_MAP = {"1": "up", "2": "down", "3": "testing"}

    interfaces: dict = {}
    for oid_str, value in rows:
        parts = oid_str.split(".")
        if len(parts) < 2:
            continue
        col, idx = parts[-2], parts[-1]
        if col not in IF_COLS:
            continue
        field = IF_COLS[col]
        if idx not in interfaces:
            interfaces[idx] = {"index": idx}
        if field in ("admin_status", "oper_status"):
            interfaces[idx][field] = STATUS_MAP.get(value, value)
        else:
            interfaces[idx][field] = value

    return list(interfaces.values())
