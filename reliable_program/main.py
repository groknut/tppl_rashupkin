import threading
import time

from src.cli import SERVERS, parse_args
from src.request import progress, worker


def main():
    args = parse_args()
    stop, t0 = threading.Event(), time.monotonic()
    deadline, states, threads = t0 + args.duration, {}, []

    for name, (port, size, fmt, csv, hdr) in SERVERS.items():
        f = open(csv, "w")
        f.write(hdr)
        f.flush()
        state = {"lock": threading.Lock(), "received": 0, "valid": 0,
                 "saved": 0, "connects": 0, "sentinel": 0, "dedup": set(), "file": f}
        states[name] = state
        for _ in range(args.connections):
            th = threading.Thread(
                target=worker, daemon=True,
                args=(name, port, size, fmt, stop, deadline, state))
            th.start()
            threads.append(th)

    threading.Thread(target=progress, args=(states, stop, t0),
                     daemon=True).start()
    print(f"Collecting {args.duration}s, {args.connections} conn/server...",
          flush=True)

    try:
        time.sleep(max(0, deadline - time.monotonic()))
    except KeyboardInterrupt:
        print("Interrupted, finalizing...", flush=True)
    finally:
        stop.set()
        for th in threads:
            th.join(timeout=5)
        for s in states.values():
            try:
                s["file"].flush()
                s["file"].close()
            except OSError:
                pass

    print("--- Summary ---", flush=True)
    for name in SERVERS:
        s = states[name]
        print(f"{name}: received={s['received']}, valid={s['valid']}, "
              f"saved={s['saved']}", flush=True)
        print(f"  details: connects={s['connects']}, "
              f"sentinel={s['sentinel']}", flush=True)


if __name__ == "__main__":
    main()
