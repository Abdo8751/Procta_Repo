"""Flask app of the phone dashboard.

Phone (token in the URL is the only key):
  GET  /s/<token>                              the alert page (Add to Home Screen -> full-screen app)
  GET  /api/s/<token>/alerts                   all alerts of the session (polling fallback)
  GET  /api/s/<token>/stream                   Server-Sent Events: "changed" whenever an alert arrives or changes
  POST /api/s/<token>/alerts/<id>/decision     {"decision": "ok" | "ignore" | null}   (null = undo)
  GET  /media/<token>/<file>                   the alert frames
Pipeline, on the laptop only (loopback):
  POST  /api/s/<token>/alerts                  multipart: packet (JSON) + frame1..frame3 (JPEG)
  PATCH /api/s/<token>/alerts/<id>             {"sightings": .., "last_seen": ..}
Laptop only:
  GET  /host                                   big QR code, session name, End session (reloads by itself when a
                                               new session starts)
  GET  /host/token                             {"token": .., "name": ..} of the session shown on /host
  POST /host/new                               {"name": ..} + header X-PROCTA: 1 -> ends the current session and
                                               starts a new one (new token, new QR); the Webots editor calls this
                                               for every run
  POST /host/end
A wrong or ended token answers 404 "Session not found".
"""

import io
import json
import time
from pathlib import Path

from flask import Flask, Response, abort, jsonify, render_template, request, send_from_directory

from .store import Store

HERE = Path(__file__).resolve().parent
LOOPBACK = {"127.0.0.1", "::1", "::ffff:127.0.0.1"}
MAX_FRAME_BYTES = 600_000


def create_app(root, token=None, url=None):
    """root: the sessions/ folder. token / url: the session this server hosts (for /host)."""
    app = Flask(__name__, template_folder=str(HERE / "templates"), static_folder=str(HERE / "static"),
                static_url_path="/static")
    app.config["MAX_CONTENT_LENGTH"] = 4 * MAX_FRAME_BYTES
    store = Store(root)
    app.config.update(STORE=store, HOST_TOKEN=token, HOST_URL=url,
                      HOST_BASE=url.split("/s/")[0] if url and "/s/" in url else None)

    def need_session(tok):
        s = store.session(tok)
        if s is None:
            abort(404)
        return s

    def need_local():
        if request.remote_addr not in LOOPBACK:
            abort(403)

    @app.errorhandler(404)
    def not_found(_):
        if request.path.startswith("/api/"):
            return jsonify(error="Session not found"), 404
        return render_template("not_found.html"), 404

    @app.errorhandler(403)
    def forbidden(_):
        return jsonify(error="only allowed from the laptop running PROCTA"), 403

    @app.after_request
    def no_cache(resp):
        if request.path.startswith(("/api/", "/s/", "/host")):
            resp.headers["Cache-Control"] = "no-store"
        resp.headers["X-Content-Type-Options"] = "nosniff"
        resp.headers["Referrer-Policy"] = "no-referrer"          # the token never leaks to other sites
        return resp

    # ------------------------------------------------------------ phone
    @app.get("/")
    def index():
        abort(404)

    @app.get("/s/<token>")
    def page(token):
        s = need_session(token)
        return render_template("app.html", token=token, name=s["name"], created=s["created"])

    @app.get("/manifest/<token>.json")
    def manifest(token):
        s = need_session(token)
        return jsonify({"name": f"PROCTA · {s['name']}", "short_name": "PROCTA", "start_url": f"/s/{token}",
                        "scope": "/", "display": "standalone", "background_color": "#ffffff", "theme_color": "#1f4e8c",
                        "icons": [{"src": "/static/icon-192.png", "sizes": "192x192", "type": "image/png"},
                                  {"src": "/static/icon-512.png", "sizes": "512x512", "type": "image/png"}]})

    @app.get("/api/s/<token>/alerts")
    def list_alerts(token):
        s = need_session(token)
        alerts = store.alerts(token)
        limit = max(1, min(request.args.get("limit", 200, type=int), 5000))     # a B0 flood: only the newest
        return jsonify(session={"name": s["name"], "created": s["created"]}, alerts=alerts[-limit:],
                       total=len(alerts), pending=sum(1 for a in alerts if not a.get("decision")),
                       version=store.version)

    @app.get("/api/s/<token>/stream")
    def stream(token):
        need_session(token)

        def gen():
            seen = -1
            yield "retry: 3000\n\n"
            last_beat = time.time()
            while True:
                with store.changed:
                    if store.version == seen:
                        store.changed.wait(timeout=15)
                    v = store.version
                if store.session(token) is None:
                    yield "event: ended\ndata: {}\n\n"
                    return
                if v != seen:
                    seen = v
                    yield f"event: changed\ndata: {json.dumps({'version': v})}\n\n"
                elif time.time() - last_beat >= 14:
                    yield ": keep-alive\n\n"
                    last_beat = time.time()
        return Response(gen(), mimetype="text/event-stream", headers={"X-Accel-Buffering": "no"})

    @app.post("/api/s/<token>/alerts/<int:aid>/decision")
    def decision(token, aid):
        need_session(token)
        body = request.get_json(silent=True) or {}
        d = body.get("decision")
        if d not in ("ok", "ignore", None):
            return jsonify(error="decision must be ok, ignore or null"), 400
        a = store.decide(token, aid, d)
        if a is None:
            abort(404)
        return jsonify(a)

    @app.get("/media/<token>/<path:name>")
    def media(token, name):
        need_session(token)
        if "/" in name or "\\" in name or not name.endswith(".jpg"):
            abort(404)
        resp = send_from_directory(store.root / token / "clips", name, mimetype="image/jpeg")
        resp.headers["Cache-Control"] = "private, max-age=86400"
        return resp

    # ------------------------------------------------------------ pipeline (laptop only)
    @app.post("/api/s/<token>/alerts")
    def create_alert(token):
        need_local()
        need_session(token)
        try:
            packet = json.loads(request.form.get("packet") or (request.files["packet"].read().decode()
                                                               if "packet" in request.files else "{}"))
        except ValueError:
            return jsonify(error="packet is not JSON"), 400
        if not isinstance(packet, dict) or not packet.get("event"):
            return jsonify(error="packet needs at least an event"), 400
        frames = []
        for i in (1, 2, 3):
            f = request.files.get(f"frame{i}")
            if f is None:
                continue
            data = f.read(MAX_FRAME_BYTES + 1)
            if len(data) > MAX_FRAME_BYTES or not data.startswith(b"\xff\xd8"):
                return jsonify(error=f"frame{i} must be a JPEG under {MAX_FRAME_BYTES // 1000} kB"), 400
            frames.append(data)
        a = store.add_alert(token, packet, frames)
        return jsonify(a), 201

    @app.patch("/api/s/<token>/alerts/<int:aid>")
    def patch_alert(token, aid):
        need_local()
        need_session(token)
        a = store.update_alert(token, aid, request.get_json(silent=True) or {})
        if a is None:
            abort(404)
        return jsonify(a)

    # ------------------------------------------------------------ laptop host page
    @app.get("/host")
    def host():
        need_local()
        tok = app.config["HOST_TOKEN"]
        s = store.session(tok) if tok else None
        return render_template("host.html", session=s, url=app.config["HOST_URL"], token=tok)

    @app.get("/host/qr.png")
    def host_qr():
        need_local()
        if not app.config["HOST_URL"]:
            abort(404)
        import qrcode
        img = qrcode.make(app.config["HOST_URL"], box_size=12, border=2)
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        return Response(buf.getvalue(), mimetype="image/png")

    @app.get("/host/token")
    def host_token():
        need_local()
        tok = app.config["HOST_TOKEN"]
        s = store.session(tok) if tok else None
        return jsonify(token=tok, name=s["name"] if s else None, url=app.config["HOST_URL"])

    @app.post("/host/new")
    def host_new():
        need_local()
        if request.headers.get("X-PROCTA") != "1":          # a web page cannot send this header to us (no CORS)
            abort(403)
        name = str((request.get_json(silent=True) or {}).get("name") or "Exam session")[:80]
        old = app.config["HOST_TOKEN"]
        if old:
            store.end_session(old)
        tok = store.create_session(name)
        base = app.config.get("HOST_BASE") or request.host_url.rstrip("/")
        if app.config.get("LIVE_IP") and base:            # the laptop may have changed network (e.g. a hotspot)
            from .__main__ import lan_ip
            scheme, rest = base.split("://", 1)
            port = rest.rsplit(":", 1)[1] if ":" in rest else ""
            base = f"{scheme}://{lan_ip()}" + (f":{port}" if port else "")
            app.config["HOST_BASE"] = base
        url = f"{base}/s/{tok}"
        store.set_active(tok, url)
        app.config.update(HOST_TOKEN=tok, HOST_URL=url)
        return jsonify(token=tok, url=url, name=name, ended=old)

    @app.post("/host/end")
    def host_end():
        need_local()
        tok = app.config["HOST_TOKEN"]
        if not tok or request.form.get("token") != tok:      # a page in the laptop's browser cannot guess it
            abort(403)
        store.end_session(tok)
        return render_template("host.html", session=None, url=None, token=tok, ended=True)

    return app
