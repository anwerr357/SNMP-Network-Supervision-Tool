"""
Minimal UDP SNMP v2c simulator for local testing.
Responds to GET requests on port 16100 (no root required).
Run this in a separate terminal, then test against 127.0.0.1:16100.
"""

import socket
import struct
import threading

PORT = 16100
COMMUNITY = b"public"

# OID bytes → response value bytes (simplified BER encoding)
# We pre-encode simple responses manually for the OIDs we care about.
RESPONSES = {
    "1.3.6.1.2.1.1.1.0": b"Linux test-device 5.15.0",
    "1.3.6.1.2.1.1.3.0": None,   # TimeTicks — handled dynamically
    "1.3.6.1.2.1.1.4.0": b"admin@example.com",
    "1.3.6.1.2.1.1.5.0": b"test-router-01",
    "1.3.6.1.2.1.1.6.0": b"Lab Room 42",
    "1.3.6.1.2.1.1.6.0": b"Lab Room 42",
    "1.3.6.1.2.1.1.2.0": b"\x2b\x06\x01\x04\x01\x8f\x51\x04",  # fake OID
}


def encode_oid(oid_str: str) -> bytes:
    parts = [int(x) for x in oid_str.split(".")]
    # First two components encoded as 40*first + second
    encoded = [40 * parts[0] + parts[1]]
    for part in parts[2:]:
        if part == 0:
            encoded.append(0)
        else:
            buf = []
            while part:
                buf.append(part & 0x7F)
                part >>= 7
            buf.reverse()
            for i, b in enumerate(buf):
                encoded.append(b | (0x80 if i < len(buf) - 1 else 0))
    return bytes(encoded)


def tlv(tag: int, value: bytes) -> bytes:
    length = len(value)
    if length < 128:
        return bytes([tag, length]) + value
    elif length < 256:
        return bytes([tag, 0x81, length]) + value
    else:
        return bytes([tag, 0x82, length >> 8, length & 0xFF]) + value


def encode_integer(n: int) -> bytes:
    if n == 0:
        return b"\x00"
    result = []
    while n:
        result.append(n & 0xFF)
        n >>= 8
    result.reverse()
    if result[0] & 0x80:
        result.insert(0, 0)
    return bytes(result)


def parse_oid_from_request(data: bytes):
    """Extremely simplified: extract the OID string from a GET request."""
    try:
        # Walk through the packet to find OID tag (0x06)
        i = 0
        oids = []
        while i < len(data):
            if data[i] == 0x06:  # OID tag
                length = data[i + 1]
                oid_bytes = data[i + 2: i + 2 + length]
                # Decode OID bytes
                parts = []
                first = oid_bytes[0]
                parts.append(first // 40)
                parts.append(first % 40)
                j = 1
                while j < len(oid_bytes):
                    val = 0
                    while j < len(oid_bytes):
                        b = oid_bytes[j]
                        j += 1
                        val = (val << 7) | (b & 0x7F)
                        if not (b & 0x80):
                            break
                    parts.append(val)
                oids.append(".".join(str(p) for p in parts))
                i += 2 + length
            else:
                i += 1
        # Skip community OID if present; return last OID (the queried one)
        return oids[-1] if oids else None
    except Exception:
        return None


def build_response(request: bytes, oid_str: str, value_bytes: bytes, value_tag: int = 0x04) -> bytes:
    """Build a minimal SNMP GET-Response packet."""
    import time

    # Extract request-id (bytes 14..17 roughly — simplified)
    # We'll just mirror the first 20 bytes of the request header for simplicity.
    # A real implementation would parse PDU properly.

    oid_encoded = encode_oid(oid_str)
    oid_tlv = tlv(0x06, oid_encoded)

    if value_tag == 0x43:  # TimeTicks
        ticks = int(time.monotonic() * 100) & 0xFFFFFFFF
        val_bytes = encode_integer(ticks)
    else:
        val_bytes = value_bytes

    value_tlv = tlv(value_tag, val_bytes)
    varbind = tlv(0x30, oid_tlv + value_tlv)
    varbind_list = tlv(0x30, varbind)

    # Extract request-id from incoming packet (very naive)
    req_id_bytes = b"\x00\x00\x00\x01"
    try:
        # Find integer tag 0x02 after PDU type tag
        idx = request.index(0xA0)  # GET-Request PDU
        idx += 2  # skip tag+length
        if request[idx] == 0x02:
            rid_len = request[idx + 1]
            req_id_bytes = request[idx + 2: idx + 2 + rid_len]
    except (ValueError, IndexError):
        pass

    req_id_tlv = tlv(0x02, req_id_bytes)
    error_status = tlv(0x02, b"\x00")
    error_index  = tlv(0x02, b"\x00")

    pdu = tlv(0xA2, req_id_tlv + error_status + error_index + varbind_list)

    version   = tlv(0x02, b"\x01")           # SNMPv2c = 1
    community = tlv(0x04, COMMUNITY)
    message   = tlv(0x30, version + community + pdu)
    return message


def handle(data: bytes, addr, sock: socket.socket):
    oid = parse_oid_from_request(data)
    if oid is None:
        return

    if oid in RESPONSES:
        raw = RESPONSES[oid]
        if raw is None:
            # TimeTicks
            response = build_response(data, oid, b"", value_tag=0x43)
        else:
            response = build_response(data, oid, raw, value_tag=0x04)
        sock.sendto(response, addr)


def run_simulator():
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.bind(("127.0.0.1", PORT))
    print(f"SNMP simulator listening on 127.0.0.1:{PORT} (community=public)")
    print("Press Ctrl-C to stop.\n")
    try:
        while True:
            data, addr = sock.recvfrom(4096)
            threading.Thread(target=handle, args=(data, addr, sock), daemon=True).start()
    except KeyboardInterrupt:
        print("\nSimulator stopped.")
    finally:
        sock.close()


if __name__ == "__main__":
    run_simulator()
