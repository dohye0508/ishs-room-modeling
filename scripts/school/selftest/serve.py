# 검사용 로컬 서버(동시 접속 넉넉하게): python selftest/serve.py 8778
import functools
import http.server
import sys
from pathlib import Path


class S(http.server.ThreadingHTTPServer):
    request_queue_size = 256


class H(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def end_headers(self):
        self.send_header("Cache-Control", "no-cache")
        super().end_headers()


S(("127.0.0.1", int(sys.argv[1])), functools.partial(H, directory=str(Path(__file__).parent.parent))).serve_forever()
