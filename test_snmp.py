"""
Quick CLI test for snmp_engine.py.
Usage:
    python3 test_snmp.py <host> [community] [oid]

Examples:
    python3 test_snmp.py 192.168.1.1
    python3 test_snmp.py demo.snmplabs.com public sysUpTime
    python3 test_snmp.py localhost public 1.3.6.1.2.1.1.1.0
"""

import sys
from snmp_engine import (
    get_system_info, get_interfaces,
    snmp_get, SNMPError, COMMON_OIDS,
)


def separator(title=""):
    print(f"\n{'─'*50}")
    if title:
        print(f"  {title}")
        print(f"{'─'*50}")


def main():
    host      = sys.argv[1] if len(sys.argv) > 1 else "demo.snmplabs.com"
    community = sys.argv[2] if len(sys.argv) > 2 else "public"
    custom_oid = sys.argv[3] if len(sys.argv) > 3 else None

    print(f"Target : {host}")
    print(f"Community: {community}")

    # --- System info ---
    separator("System Information")
    try:
        info = get_system_info(host, community)
        for key, val in info.items():
            print(f"  {key:<15} : {val}")
    except SNMPError as e:
        print(f"  ERROR: {e}")

    # --- Custom OID ---
    if custom_oid:
        separator(f"Custom GET: {custom_oid}")
        try:
            val = snmp_get(host, custom_oid, community)
            print(f"  Result: {val}")
        except SNMPError as e:
            print(f"  ERROR: {e}")

    # --- Interface table ---
    separator("Interface Table")
    try:
        ifaces = get_interfaces(host, community)
        if not ifaces:
            print("  No interfaces found.")
        for iface in ifaces:
            admin = iface.get("admin_status", "?")
            oper  = iface.get("oper_status", "?")
            descr = iface.get("descr", "?")
            print(f"  [{iface.get('index','?')}] {descr:<20} admin={admin}  oper={oper}")
    except SNMPError as e:
        print(f"  ERROR: {e}")

    separator()
    print("Done.")


if __name__ == "__main__":
    main()
