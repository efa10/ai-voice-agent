"""Local, isolated voice practice server. Real ElevenLabs widget runs in browser."""
import json
import time
from pathlib import Path
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from threading import Lock
from uuid import uuid4
from urllib.request import urlopen
from app.policy import seed, execute_offline, output

ROOT = Path(__file__).resolve().parent / "web"
SESSIONS = {}
LOCK = Lock()
PORT = 8090


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *a, **kw):
        super().__init__(*a, directory=str(ROOT), **kw)

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        super().end_headers()

    def respond(self, payload, status=200):
        raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        if self.path != "/api/status":
            return super().do_GET()
        # GET-only checks. Never hit a workflow webhook or start a paid call.
        def probe(url):
            try:
                with urlopen(url, timeout=1.5) as result:
                    return result.status == 200
            except Exception:
                return False
        backend = probe("http://127.0.0.1:8001/health")
        n8n = probe("http://127.0.0.1:5678/healthz") or probe("http://127.0.0.1:5678/")
        ngrok = False
        try:
            with urlopen("http://127.0.0.1:4040/api/tunnels", timeout=1.5) as result:
                tunnels = json.load(result).get("tunnels", [])
                ngrok = any(t.get("public_url", "").startswith("https://") and str(t.get("config", {}).get("addr", "")).rstrip("/").endswith(":5678") for t in tunnels)
        except Exception:
            pass
        return self.respond({"backend": backend, "n8n": n8n, "ngrok": ngrok})

    def do_POST(self):
        # No CORS: the local website is the only intended client.
        if self.headers.get("Origin") not in (None, f"http://localhost:{PORT}", f"http://127.0.0.1:{PORT}"):
            return self.respond({"error": "Local origin required"}, 403)
        if self.path not in ("/api/practice/start", "/api/practice/turn", "/api/practice/end"):
            return self.respond({"error": "Unknown route"}, 404)
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= 16000:
                return self.respond({"error": "Invalid request size"}, 400)
            body = json.loads(self.rfile.read(length))
            if not isinstance(body, dict):
                raise ValueError()
        except (ValueError, UnicodeError):
            return self.respond({"error": "Invalid JSON"}, 400)
        with LOCK:
            now = time.monotonic()
            for key in list(SESSIONS):
                if now - SESSIONS[key]["last"] > 3600:
                    del SESSIONS[key]
            if self.path == "/api/practice/start":
                if len(SESSIONS) >= 50:
                    del SESSIONS[min(SESSIONS, key=lambda s: SESSIONS[s]["last"])]
                sid = uuid4().hex
                SESSIONS[sid] = {"db": seed(), "last": now}
                lang = "hi" if body.get("language") == "hi" else "en"
                message = ("नमस्ते! मैं श्रमी, आपकी उपकरण मरम्मत सहायक हूँ। अपनी विजिट की पुष्टि के लिए एक, रद्द करने के लिए दो, और समय बदलने के लिए तीन बोलिए।"
                           if lang == "hi" else
                           "Hello! This is Shramii, your AI appliance repair assistant. To confirm your scheduled repair visit, say one. To cancel, say two. To reschedule, say three.")
                return self.respond({"session": sid, "message": message, "status": "booked", "language":lang})
            sid = body.get("session")
            if not isinstance(sid, str) or sid not in SESSIONS:
                return self.respond({"error": "Practice session ended. Start a new one."}, 400)
            if self.path == "/api/practice/end":
                del SESSIONS[sid]
                return self.respond({"ok": True})
            utterance = body.get("utterance")
            if not isinstance(utterance, str) or not utterance.strip() or len(utterance) > 4000:
                return self.respond({"error": "No clear speech was received"}, 400)
            s = SESSIONS[sid]
            s["last"] = now
            event = {"visit_id": "V03", "utterance": utterance.strip(), "event_id": uuid4().hex,
                     "conversation_id": sid, "event_type": "reply", "language": "hi" if body.get("language") == "hi" else "en"}
            result = output(execute_offline(s["db"], event))
            a = result["agent_response"]
            a["language"] = result["sheet_row"]["language"]
            return self.respond(a)

    def log_message(self, fmt, *args):
        # Do not log spoken transcript or secrets.
        super().log_message(fmt, *args)


if __name__ == "__main__":
    httpd = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    print(f"Shramii voice website: http://localhost:{PORT}", flush=True)
    print("Practice is isolated. Actual ElevenLabs calls start only when you use its live widget.", flush=True)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
    finally:
        httpd.server_close()
