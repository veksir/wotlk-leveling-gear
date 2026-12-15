"""Sirve tolltip.html por http en un puerto libre. Con file:// Chromium (headless) a veces pierde el
localStorage al recargar, lo que hacía intermitentes los tests de persistencia."""
import functools
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
_server = None


class _Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def page_url(name="tolltip.html"):
    global _server
    if _server is None:
        _server = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(_Quiet, directory=str(ROOT)))
        threading.Thread(target=_server.serve_forever, daemon=True).start()
    return f"http://127.0.0.1:{_server.server_address[1]}/{name}"
