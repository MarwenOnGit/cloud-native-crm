import contextlib
import http.server
import threading

import httpcore
import httpx
from crm_common.http import options


class Handler(http.server.BaseHTTPRequestHandler):
    def do_POST(self):
        self.send_response(200)
        self.end_headers()

    def log_message(self, *args):
        pass


@contextlib.contextmanager
def server():
    httpd = http.server.HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    try:
        yield httpd.server_port
    finally:
        httpd.shutdown()
        httpd.server_close()


def test_a_lost_connection_is_tried_again(monkeypatch):
    attempts = []
    connect = httpcore.SyncBackend.connect_tcp

    def lose_the_first_two(self, *args, **kwargs):
        attempts.append(kwargs["timeout"])
        if len(attempts) < 3:
            raise httpcore.ConnectTimeout
        return connect(self, *args, **kwargs)

    monkeypatch.setattr(httpcore.SyncBackend, "connect_tcp", lose_the_first_two)
    with server() as port, httpx.Client(**options(httpx.HTTPTransport, "2")) as client:
        assert client.post(f"http://127.0.0.1:{port}/").status_code == 200
    assert attempts == [1, 1, 1]
