"""
Demo agent — simulates a small network of SNMP-capable devices.

When enabled, patches scanner._probe_device and snmp_engine.get_interfaces
so the full application stack (ScanSession, DeviceStatus, GUI, reports) runs
exactly as it would against real hardware — only the data is simulated.

Usage:
    import demo_agent
    demo_agent.enable()    # activate simulation
    demo_agent.disable()   # restore real network calls
    demo_agent.active()    # True / False
"""

import time
import random
from unittest.mock import patch

import scanner as _scanner_mod
import snmp_engine as _snmp_mod
from scanner import DeviceStatus

# ---------------------------------------------------------------------------
# Simulated network topology  (192.168.1.0/24)
# ---------------------------------------------------------------------------
_DEVICES: dict = {
    "192.168.1.1": {
        "sysName":     "core-router-01",
        "sysDescr":    "Cisco IOS Software, Version 15.7(3)M, RELEASE SOFTWARE",
        "sysContact":  "netadmin@example.com",
        "sysLocation": "Server Room A — Rack 1",
        "sysObjectID": "1.3.6.1.4.1.9.1.1",
        "interfaces": [
            {"index":"1","descr":"GigabitEthernet0/0","type":"6",
             "speed":"1000000000","mtu":"1500","phys_addr":"aa:bb:cc:00:01:01",
             "admin_status":"up","oper_status":"up"},
            {"index":"2","descr":"GigabitEthernet0/1","type":"6",
             "speed":"1000000000","mtu":"1500","phys_addr":"aa:bb:cc:00:01:02",
             "admin_status":"up","oper_status":"up"},
            {"index":"3","descr":"Serial0/0","type":"22",
             "speed":"1544000","mtu":"1500","phys_addr":"",
             "admin_status":"up","oper_status":"down"},
        ],
    },
    "192.168.1.2": {
        "sysName":     "core-router-02",
        "sysDescr":    "Cisco IOS Software, Version 15.7(3)M, RELEASE SOFTWARE",
        "sysContact":  "netadmin@example.com",
        "sysLocation": "Server Room A — Rack 2",
        "sysObjectID": "1.3.6.1.4.1.9.1.1",
        "interfaces": [
            {"index":"1","descr":"GigabitEthernet0/0","type":"6",
             "speed":"1000000000","mtu":"1500","phys_addr":"aa:bb:cc:00:02:01",
             "admin_status":"up","oper_status":"up"},
            {"index":"2","descr":"GigabitEthernet0/1","type":"6",
             "speed":"1000000000","mtu":"1500","phys_addr":"aa:bb:cc:00:02:02",
             "admin_status":"up","oper_status":"up"},
        ],
    },
    "192.168.1.10": {
        "sysName":     "sw-access-floor1",
        "sysDescr":    "Cisco Catalyst 2960-X Series, Version 15.2",
        "sysContact":  "netadmin@example.com",
        "sysLocation": "Floor 1 — Wiring Closet",
        "sysObjectID": "1.3.6.1.4.1.9.1.1208",
        "interfaces": [
            {"index": str(i),
             "descr": f"FastEthernet0/{i}", "type": "6",
             "speed": "100000000", "mtu": "1500",
             "phys_addr": f"aa:bb:cc:10:{i:02x}:01",
             "admin_status": "up",
             "oper_status": "up" if i % 4 != 0 else "down"}
            for i in range(1, 9)
        ],
    },
    "192.168.1.11": {
        "sysName":     "sw-access-floor2",
        "sysDescr":    "Cisco Catalyst 2960-X Series, Version 15.2",
        "sysContact":  "netadmin@example.com",
        "sysLocation": "Floor 2 — Wiring Closet",
        "sysObjectID": "1.3.6.1.4.1.9.1.1208",
        "interfaces": [
            {"index": str(i),
             "descr": f"FastEthernet0/{i}", "type": "6",
             "speed": "100000000", "mtu": "1500",
             "phys_addr": f"aa:bb:cc:11:{i:02x}:01",
             "admin_status": "up", "oper_status": "up"}
            for i in range(1, 9)
        ],
    },
    "192.168.1.20": {
        "sysName":     "srv-linux-web",
        "sysDescr":    "Linux srv-web 5.15.0-91-generic #101-Ubuntu SMP x86_64",
        "sysContact":  "sysadmin@example.com",
        "sysLocation": "Server Room A — Rack 3",
        "sysObjectID": "1.3.6.1.4.1.8072.3.2.10",
        "interfaces": [
            {"index":"1","descr":"lo","type":"24","speed":"10000000",
             "mtu":"65536","phys_addr":"","admin_status":"up","oper_status":"up"},
            {"index":"2","descr":"eth0","type":"6","speed":"1000000000",
             "mtu":"1500","phys_addr":"aa:bb:cc:20:00:01",
             "admin_status":"up","oper_status":"up"},
        ],
    },
    "192.168.1.21": {
        "sysName":     "srv-linux-db",
        "sysDescr":    "Linux srv-db 5.15.0-91-generic #101-Ubuntu SMP x86_64",
        "sysContact":  "sysadmin@example.com",
        "sysLocation": "Server Room A — Rack 3",
        "sysObjectID": "1.3.6.1.4.1.8072.3.2.10",
        "interfaces": [
            {"index":"1","descr":"lo","type":"24","speed":"10000000",
             "mtu":"65536","phys_addr":"","admin_status":"up","oper_status":"up"},
            {"index":"2","descr":"eth0","type":"6","speed":"1000000000",
             "mtu":"1500","phys_addr":"aa:bb:cc:21:00:01",
             "admin_status":"up","oper_status":"up"},
            {"index":"3","descr":"eth1","type":"6","speed":"1000000000",
             "mtu":"1500","phys_addr":"aa:bb:cc:21:00:02",
             "admin_status":"up","oper_status":"down"},
        ],
    },
    "192.168.1.30": {
        "sysName":     "printer-rdc",
        "sysDescr":    "HP LaserJet Pro MFP — Firmware 20230101",
        "sysContact":  "support@example.com",
        "sysLocation": "RDC — Bureau 104",
        "sysObjectID": "1.3.6.1.4.1.11.2.3.9.1",
        "interfaces": [
            {"index":"1","descr":"eth0","type":"6","speed":"100000000",
             "mtu":"1500","phys_addr":"aa:bb:cc:30:00:01",
             "admin_status":"up","oper_status":"up"},
        ],
    },
}

# Reachable by ping but SNMP not configured
_NO_SNMP = {"192.168.1.50", "192.168.1.51"}

_SNMP_IPS = set(_DEVICES.keys())

# Stable per-device uptime base (randomised once at import)
_UPTIME_BASE   = {ip: random.randint(3_600, 30 * 86_400) for ip in _SNMP_IPS}
_SESSION_START = time.time()


def _uptime(ip: str) -> str:
    elapsed = int(time.time() - _SESSION_START)
    total   = _UPTIME_BASE.get(ip, 3_600) + elapsed
    days, r  = divmod(total, 86_400)
    hours, r = divmod(r, 3_600)
    mins, s  = divmod(r, 60)
    return f"{days}d {hours:02d}:{mins:02d}:{s:02d}"


# ---------------------------------------------------------------------------
# Fake implementations
# ---------------------------------------------------------------------------
def _fake_probe_device(ip: str, community: str, port: int, snmp_timeout: int) -> DeviceStatus:
    """Drop-in replacement for scanner._probe_device."""
    device = DeviceStatus(ip=ip)

    reachable = ip in _SNMP_IPS or ip in _NO_SNMP
    device.reachable = reachable

    if not reachable:
        return device

    data = _DEVICES.get(ip)
    if data is None:
        # Reachable but no SNMP
        device.error = "SNMP timeout"
        return device

    device.snmp_ok   = True
    device.name      = data["sysName"]
    device.descr     = data["sysDescr"]
    device.uptime    = _uptime(ip)
    device.contact   = data["sysContact"]
    device.location  = data["sysLocation"]
    device.object_id = data["sysObjectID"]
    return device


def _fake_get_interfaces(host: str, community="public", port=161, timeout=2) -> list:
    """Drop-in replacement for snmp_engine.get_interfaces."""
    from snmp_engine import SNMPTimeout
    if host not in _SNMP_IPS:
        raise SNMPTimeout(f"Timeout reaching {host}")
    return list(_DEVICES[host]["interfaces"])


# ---------------------------------------------------------------------------
# Enable / disable
# ---------------------------------------------------------------------------
_patches: list = []
_active = False


def enable():
    global _active
    if _active:
        return
    _patches.append(patch.object(_scanner_mod, "_probe_device",  _fake_probe_device))
    _patches.append(patch.object(_snmp_mod,    "get_interfaces", _fake_get_interfaces))
    for p in _patches:
        p.start()
    _active = True


def disable():
    global _active
    for p in _patches:
        p.stop()
    _patches.clear()
    _active = False


def active() -> bool:
    return _active


def subnet() -> str:
    return "192.168.1.0/24"
