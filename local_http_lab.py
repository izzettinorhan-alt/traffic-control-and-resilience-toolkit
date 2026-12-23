"""Actual loopback HTTP admission test; coordinated contention, no benchmark."""
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Event,Thread,Lock
from urllib.request import urlopen
from urllib.error import HTTPError
from permit_pool import PermitPool
import json

def run():
    pool=PermitPool(2)
    started=Event()
    release=Event()
    lock=Lock()
    accepted=0
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args):
            pass
        def do_GET(self):
            nonlocal accepted
            claim=pool.acquire()
            if claim is None:
                self.send_response(503)
                self.end_headers()
                return
            with claim:
                with lock:
                    accepted+=1
                    if accepted>=2:
                        started.set()
                if not release.wait(10):
                    self.send_response(504)
                    self.end_headers()
                    return
                self.send_response(200)
                self.end_headers()
    server=ThreadingHTTPServer(("127.0.0.1",0),Handler)
    thread=Thread(target=server.serve_forever,daemon=True)
    thread.start()
    url=f"http://127.0.0.1:{server.server_port}/"
    def get():
        try:
            with urlopen(url,timeout=12) as response:
                return response.status
        except HTTPError as exc:
            with exc:
                return exc.code
    try:
        with ThreadPoolExecutor(max_workers=6) as clients:
            held=[clients.submit(get) for _ in range(2)]
            try:
                if not started.wait(8):
                    raise RuntimeError("holders did not enter")
                denied=[clients.submit(get) for _ in range(4)]
                statuses=[f.result(timeout=12) for f in denied]
                during=pool.snapshot()
            finally:
                release.set()
            initial=[f.result(timeout=12) for f in held]
            after=get()
        return dict(held_statuses=initial,contending_statuses=statuses,
                    during=during,recovery_status=after,final=pool.snapshot())
    finally:
        release.set()
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)

if __name__=="__main__":
    print(json.dumps(run()))
