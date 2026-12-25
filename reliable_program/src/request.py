import random
import socket
import struct
import threading
import time

from src.cli import (
    BACKOFF_INIT,
    BACKOFF_MAX,
    CONNECT_TO,
    GET,
    GRANTED,
    HOSTS,
    JITTER_MAX,
    KEY,
    PRESS_RANGE,
    PROGRESS_EVERY,
    RECV_TO,
    TEMP_RANGE,
)

_pref, _pref_lock = {}, threading.Lock()


def _close(sock):
    if sock is not None:
        try:
            sock.close()
        except OSError:
            pass


def _plausible(name, values):
    """Фильтр sentinel-значений (temperature ~999.99, pressure ~-500)."""
    if name == "server1":
        _, temp, press = values
        return (TEMP_RANGE[0] <= temp <= TEMP_RANGE[1]
                and PRESS_RANGE[0] <= press <= PRESS_RANGE[1])
    return True


def recv_exact(sock, size):
    """Read exactly `size` bytes; raise on EOF."""
    data = bytearray()
    while len(data) < size:
        chunk = sock.recv(size - len(data))
        if not chunk:
            raise ConnectionError("Server closed connection")
        data += chunk
    return bytes(data)


def connect(name, port, stop, deadline):
    """Connect and authorize; try each host (preferred first)."""
    with _pref_lock:
        pref = _pref.get(name)
    hosts = ([pref] + [h for h in HOSTS if h != pref]) if pref else HOSTS

    for host in hosts:
        if stop.is_set() or time.monotonic() >= deadline:
            return None
        try:
            sock = socket.create_connection((host, port), timeout=CONNECT_TO)
        except OSError:
            continue
        try:
            sock.settimeout(RECV_TO)
            sock.sendall(KEY)
            if recv_exact(sock, len(GRANTED)) == GRANTED:
                with _pref_lock:
                    _pref[name] = host
                return sock
        except (OSError, ConnectionError):
            pass
        _close(sock)
    return None


def worker(name, port, size, fmt, stop, deadline, state):
    """Poll one connection until stop/deadline, saving valid unique packets."""
    unpack = struct.Struct(fmt).unpack
    sock, backoff = None, BACKOFF_INIT

    while not stop.is_set() and time.monotonic() < deadline:
        try:
            if sock is None:
                stop.wait(random.uniform(0, JITTER_MAX))
                sock = connect(name, port, stop, deadline)
                if sock is None:
                    stop.wait(backoff * (1 + random.random() * 0.5))
                    backoff = min(backoff * 2, BACKOFF_MAX)
                    continue
                backoff = BACKOFF_INIT
                with state["lock"]:
                    state["connects"] += 1
            sock.sendall(GET)
            packet = recv_exact(sock, size)
        except (OSError, ConnectionError):
            _close(sock)
            sock = None
            continue

        with state["lock"]:
            state["received"] += 1

        if sum(packet[:-1]) % 256 != packet[-1]:
            continue

        values = unpack(packet[:-1])

        if not _plausible(name, values):
            with state["lock"]:
                state["sentinel"] += 1
            continue

        with state["lock"]:
            state["valid"] += 1
            if values in state["dedup"]:
                continue
            state["dedup"].add(values)
            state["file"].write(",".join(map(str, values)) + "\n")
            state["file"].flush()
            state["saved"] += 1

    _close(sock)


def progress(states, stop, t0):
    while not stop.wait(PROGRESS_EVERY):
        t = time.monotonic() - t0
        parts = []
        for name, s in states.items():
            with s["lock"]:
                parts.append(f"{name}: recv={s['received']} valid={s['valid']} "
                             f"saved={s['saved']} conn={s['connects']} "
                             f"sent={s['sentinel']}")
        print(f"t={t:5.1f}s | " + " | ".join(parts), flush=True)
