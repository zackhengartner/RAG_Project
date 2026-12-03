import os
from ipaddress import ip_address
from math import ceil
from threading import Lock
from time import monotonic


def get_client_ip(request):
    if os.getenv("RENDER") == "true":
        edge_ip = request.headers.get("CF-Connecting-IP", "") # render's public edge supplies the visitor ip
        try:
            return str(ip_address(edge_ip))
        except ValueError:
            return "unknown-render-client" # share one bucket when the edge ip is missing

    if request.client:
        return request.client.host # use the connection address when running locally
    return "unknown-client"


class AskRateLimiter:
    def __init__(self, limit=5, window_seconds=60):
        self.limit = limit
        self.window_seconds = window_seconds
        self.requests_by_ip = {}
        self.next_cleanup = 0
        self.lock = Lock() # keep requests from changing the same counter at the same time

    def retry_after(self, client_ip):
        with self.lock:
            now = monotonic()
            cutoff = now - self.window_seconds

            if now >= self.next_cleanup: # remove clients who have been idle for a full window
                for ip in list(self.requests_by_ip):
                    if self.requests_by_ip[ip][-1] <= cutoff:
                        del self.requests_by_ip[ip]
                self.next_cleanup = now + self.window_seconds

            recent = []
            for time_sent in self.requests_by_ip.get(client_ip, []):
                if time_sent > cutoff: # count only requests from the last minute
                    recent.append(time_sent)

            if len(recent) >= self.limit:
                return ceil(recent[0] - cutoff) # wait until the oldest counted request expires

            recent.append(now)
            self.requests_by_ip[client_ip] = recent
            return None # allow this request through
