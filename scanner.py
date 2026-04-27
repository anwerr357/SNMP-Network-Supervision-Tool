"""
Network scanner — ping sweep + SNMP discovery over a subnet.
All blocking I/O runs in a thread pool so the GUI stays responsive.
"""

import ipaddress
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from typing import Callable, Optional

import ping3

from snmp_engine import get_system_info, SNMPError, SNMPTimeout

# ping3 should not print to stdout
ping3.EXCEPTIONS = False


# ---------------------------------------------------------------------------
# Data model
# ---------------------------------------------------------------------------
@dataclass
class DeviceStatus:
    ip: str
    reachable: bool = False
    snmp_ok: bool = False
    name: str = ""
    descr: str = ""
    uptime: str = ""
    contact: str = ""
    location: str = ""
    object_id: str = ""
    error: str = ""

    @property
    def status_label(self) -> str:
        if not self.reachable:
            return "Unreachable"
        if not self.snmp_ok:
            return "No SNMP"
        return "Up"

    @property
    def status_color(self) -> str:
        """Return a Tkinter-compatible color string for the status."""
        return {
            "Up":          "#2ecc71",
            "No SNMP":     "#f39c12",
            "Unreachable": "#e74c3c",
        }.get(self.status_label, "#95a5a6")


# ---------------------------------------------------------------------------
# Low-level probes (run in thread pool)
# ---------------------------------------------------------------------------
def _ping(ip: str, timeout: float = 1.0) -> bool:
    try:
        result = ping3.ping(ip, timeout=timeout, unit="ms")
        return result is not None and result is not False
    except Exception:
        return False


def _probe_device(
    ip: str,
    community: str,
    port: int,
    snmp_timeout: int,
) -> DeviceStatus:
    device = DeviceStatus(ip=ip)

    device.reachable = _ping(ip)
    if not device.reachable:
        return device

    try:
        info = get_system_info(
            ip, community=community, port=port, timeout=snmp_timeout
        )
        device.snmp_ok  = True
        device.name     = info.get("sysName", "")
        device.descr    = info.get("sysDescr", "")
        device.uptime   = info.get("sysUpTime", "")
        device.contact  = info.get("sysContact", "")
        device.location = info.get("sysLocation", "")
        device.object_id = info.get("sysObjectID", "")
    except SNMPTimeout:
        device.error = "SNMP timeout"
    except SNMPError as exc:
        device.error = str(exc)

    return device


# ---------------------------------------------------------------------------
# Public scan API
# ---------------------------------------------------------------------------
class ScanSession:
    """
    Manages one subnet scan.  Results arrive via callbacks so the GUI
    can update incrementally without blocking the event loop.

    Usage:
        session = ScanSession("192.168.1.0/24", on_result=..., on_done=...)
        session.start()          # non-blocking
        # ...later if needed:
        session.cancel()
    """

    def __init__(
        self,
        subnet: str,
        community: str = "public",
        port: int = 161,
        snmp_timeout: int = 2,
        max_workers: int = 50,
        on_result: Optional[Callable[[DeviceStatus], None]] = None,
        on_done: Optional[Callable[[list], None]] = None,
        on_progress: Optional[Callable[[int, int], None]] = None,
    ):
        self.subnet = subnet
        self.community = community
        self.port = port
        self.snmp_timeout = snmp_timeout
        self.max_workers = max_workers
        self.on_result = on_result
        self.on_done = on_done
        self.on_progress = on_progress

        self._cancelled = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self.results: list[DeviceStatus] = []

    def start(self):
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def cancel(self):
        self._cancelled.set()

    def is_running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def _run(self):
        try:
            network = ipaddress.ip_network(self.subnet, strict=False)
        except ValueError as exc:
            if self.on_done:
                self.on_done([])
            return

        hosts = list(network.hosts())
        total = len(hosts)
        completed = 0
        results = []

        with ThreadPoolExecutor(max_workers=self.max_workers) as executor:
            futures = {
                executor.submit(
                    _probe_device,
                    str(host),
                    self.community,
                    self.port,
                    self.snmp_timeout,
                ): str(host)
                for host in hosts
            }

            for future in as_completed(futures):
                if self._cancelled.is_set():
                    executor.shutdown(wait=False, cancel_futures=True)
                    break

                completed += 1
                try:
                    device = future.result()
                except Exception as exc:
                    ip = futures[future]
                    device = DeviceStatus(ip=ip, error=str(exc))

                results.append(device)

                if self.on_result:
                    self.on_result(device)
                if self.on_progress:
                    self.on_progress(completed, total)

        self.results = sorted(results, key=lambda d: ipaddress.ip_address(d.ip))

        if self.on_done:
            self.on_done(self.results)


def scan_subnet(
    subnet: str,
    community: str = "public",
    port: int = 161,
    snmp_timeout: int = 2,
    max_workers: int = 50,
) -> list[DeviceStatus]:
    """
    Blocking convenience wrapper — returns sorted list of DeviceStatus.
    Use ScanSession for non-blocking / GUI use.
    """
    done = threading.Event()
    results_holder = []

    def _done(results):
        results_holder.extend(results)
        done.set()

    session = ScanSession(
        subnet=subnet,
        community=community,
        port=port,
        snmp_timeout=snmp_timeout,
        max_workers=max_workers,
        on_done=_done,
    )
    session.start()
    done.wait()
    return results_holder


def poll_device(
    ip: str,
    community: str = "public",
    port: int = 161,
    snmp_timeout: int = 2,
    timeout: int = None,  # alias for snmp_timeout for convenience
) -> DeviceStatus:
    """Re-probe a single already-known device (used by the auto-refresh loop)."""
    effective_timeout = timeout if timeout is not None else snmp_timeout
    return _probe_device(ip, community, port, effective_timeout)
