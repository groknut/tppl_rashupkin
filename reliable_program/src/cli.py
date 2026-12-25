import argparse

HOSTS = ("84.237.21.36", "95.163.237.76")
KEY, GRANTED, GET = b"isu_pt", b"granted", b"get"
CONNECT_TO, RECV_TO = 0.3, 0.5
PROGRESS_EVERY = 5.0
JITTER_MAX, BACKOFF_INIT, BACKOFF_MAX = 0.4, 0.1, 3.0
TEMP_RANGE = (-50.0, 100.0)
PRESS_RANGE = (1, 2000)

# name -> (port, size, fmt, csv, header)
SERVERS = {
    "server1": (5123, 15, ">Qfh", "temp_pressure.csv",
                "timestamp_us,temperature,pressure\n"),
    "server2": (5124, 21, ">Qiii", "accel.csv", "timestamp_us,x,y,z\n"),
}


def parse_args():
    ap = argparse.ArgumentParser()
    ap.add_argument("--duration", type=float, default=60.0)
    ap.add_argument("--connections", type=int, default=4)
    return ap.parse_args()
