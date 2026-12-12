"""Pornește demo-ul MWitness fără bază de date și fără Docker: doar Python 3, nimic de instalat.

    python backend/demo.py            # http://localhost:8000/
    python backend/demo.py 8080       # alt port

Servește interfața din backend/web/app/ cu pachetul de date din backend/web/app/json/
(refăcut cu python backend/src/exporta_demo.py, după incarca_tot.sh și imagini_sentinel.py).
"""

import functools
import http.server
import sys
import threading
import webbrowser
from pathlib import Path

APP = Path(__file__).resolve().parent / "web" / "app"
port = int(sys.argv[1]) if len(sys.argv) > 1 else 8000
if not (APP / "json" / "parcuri.json").exists():
    sys.exit("Lipsește pachetul de date (backend/web/app/json/). Rulați python backend/src/exporta_demo.py.")

class FaraCache(http.server.SimpleHTTPRequestHandler):
    """Browserul cere mereu fișierele din nou, ca după un git pull să se vadă imediat datele noi (Safari ține mult în cache)."""
    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def log_message(self, *a):
        pass


handler = functools.partial(FaraCache, directory=str(APP))
server = http.server.ThreadingHTTPServer(("127.0.0.1", port), handler)
url = f"http://localhost:{port}/"
print(f"MWitness demo: {url}  (Ctrl+C oprește)")
print(f"  parcul de test: {url}#parc-DB-001   compania OMV Petrom: {url}#companie-1590082")
threading.Timer(0.8, lambda: webbrowser.open(url)).start()
try:
    server.serve_forever()
except KeyboardInterrupt:
    print("\noprit")
