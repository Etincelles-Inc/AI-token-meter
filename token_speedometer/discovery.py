"""Bounded, read-only discovery of HTTP inference servers on this computer."""
import concurrent.futures
import ctypes
import ipaddress
import os
import socket
import struct
import subprocess
from urllib.parse import urlsplit

COMMON_PORTS = (8000, 11434, 8080, 1234, 8084, 5000, 5001)
MAX_CANDIDATES = 96
NON_HTTP_PORTS = {1433, 1521, 3306, 5432, 5672, 6379, 11211, 27017}

def listening_addresses(include_pid=False):
    """Use unprivileged OS socket metadata; never inspect process command lines."""
    if os.name == "nt":
        result = []
        api = ctypes.WinDLL("iphlpapi").GetExtendedTcpTable
        api.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_ulong), ctypes.c_bool,
                        ctypes.c_ulong, ctypes.c_int, ctypes.c_ulong]
        api.restype = ctypes.c_ulong
        for family, width in ((socket.AF_INET, 24), (socket.AF_INET6, 56)):
            size = ctypes.c_ulong()
            if api(None, ctypes.byref(size), False, family, 3, 0) not in (0, 122):
                continue
            if not size.value:
                continue
            buf = ctypes.create_string_buffer(size.value)
            if api(buf, ctypes.byref(size), False, family, 3, 0):
                continue
            raw = buf.raw
            count = struct.unpack_from("=I", raw)[0]
            for index in range(min(count, (len(raw) - 4) // width)):
                offset = 4 + index * width
                if family == socket.AF_INET:
                    _, address, port, _, _, pid = struct.unpack_from("=6I", raw, offset)
                    host = socket.inet_ntop(family, struct.pack("=I", address))
                else:
                    address, _, port = struct.unpack_from("=16sII", raw, offset)
                    host = socket.inet_ntop(family, address)
                    pid = struct.unpack_from("=I", raw, offset + 52)[0]
                record = (host, socket.ntohs(port & 65535))
                result.append(record + (pid,) if include_pid else record)
        return result
    try:
        text = subprocess.run(["ss", "-H", "-lnt"], capture_output=True, text=True,
                              timeout=2, check=True).stdout
        result = []
        for line in text.splitlines():
            fields = line.split()
            if len(fields) >= 4:
                host, port = fields[3].rsplit(":", 1)
                if port.isdigit():
                    record = (host.strip("[]"), int(port))
                    result.append(record + (None,) if include_pid else record)
        return result
    except (OSError, subprocess.SubprocessError):
        return []

def candidate_urls(config):
    values = [config["upstream"]]
    values += [f"http://127.0.0.1:{port}" for port in COMMON_PORTS]
    try:
        addresses = listening_addresses()
    except (OSError, ValueError):
        addresses = []
    for host, port in sorted(set(addresses), key=lambda item: item[1]):
        try:
            address = ipaddress.ip_address(host)
        except ValueError:
            continue
        if address.is_unspecified:
            host = "::1" if address.version == 6 else "127.0.0.1"
        if address.is_link_local or address.is_multicast or port in NON_HTTP_PORTS or not 1024 <= port <= 65535:
            continue
        values.append(f"http://[{host}]:{port}" if ":" in host else f"http://{host}:{port}")
    result = []
    for url in dict.fromkeys(values):
        if urlsplit(url).port == config.get("proxy_port", 18630):
            continue
        result.append(url)
        if len(result) >= MAX_CANDIDATES:
            break
    return result

def discover(config, probe, stop=None):
    """Probe only local listeners plus the explicitly configured seed URL."""
    bases = candidate_urls(config)
    def check(base):
        if stop is not None and stop.is_set():
            return None
        candidate = {**config, "upstream": base, "_discovery": True}
        # A saved credential belongs to its exact configured origin, not other ports.
        if base != config["upstream"]:
            candidate["auth_env"] = ""
        try:
            return probe(candidate, timeout=0.4)
        except Exception:
            # One malformed/non-HTTP local listener must not abort every candidate.
            return None
    with concurrent.futures.ThreadPoolExecutor(max_workers=8, thread_name_prefix="engine-probe") as pool:
        found = list(pool.map(check, bases))
    return [value for value in found if value is not None]
