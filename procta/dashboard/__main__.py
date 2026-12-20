"""Start a phone-dashboard session:  python -m procta.dashboard --session "Room B204"

Prints the link for the invigilator's phone (and a QR code in the terminal); http://localhost:8000/host shows a
big QR code on the laptop. The phone must be on the same Wi-Fi as the laptop (see README, "Phone dashboard").
Pipelines started afterwards (scripts/live.py, the Webots editor) send their alerts to this session.
"""

import argparse
import socket
import sys
from pathlib import Path

from .server import create_app
from .store import Store

ROOT = Path(__file__).resolve().parents[2]


def lan_ip():
    """The laptop's address on the local network (no packet is sent; the OS just picks the outgoing interface)."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("10.255.255.255", 1))
        ip = s.getsockname()[0]
    except OSError:
        ip = socket.gethostbyname(socket.gethostname())
    finally:
        s.close()
    return ip


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--session", default="Exam session", help='name shown on the phone, e.g. "Room B204"')
    ap.add_argument("--port", type=int, default=8000)
    ap.add_argument("--root", default=str(ROOT / "sessions"), help="where sessions are stored")
    args = ap.parse_args(argv)

    store = Store(args.root)
    token = store.create_session(args.session)
    ip = lan_ip()
    url = f"http://{ip}:{args.port}/s/{token}"
    store.set_active(token, url)

    print(f"\nPROCTA phone dashboard - {args.session}\n")
    try:
        import qrcode
        q = qrcode.QRCode(border=1)
        q.add_data(url)
        q.print_ascii(invert=True)
    except Exception as e:                                 # a terminal that cannot print the blocks
        print(f"(no QR in this terminal: {e})")
    print(f"\n  Phone (same Wi-Fi):  {url}")
    print(f"  Laptop QR page:      http://localhost:{args.port}/host")
    print("  Windows may ask to allow Python through the firewall: allow it on PRIVATE networks.")
    print("  Pipelines started now send their alerts here. Ctrl+C or 'End session' on the host page to stop.\n")
    sys.stdout.flush()

    app = create_app(args.root, token=token, url=url)
    app.config["LIVE_IP"] = True
    try:
        app.run(host="0.0.0.0", port=args.port, threaded=True, use_reloader=False)
    finally:
        store.end_session(app.config["HOST_TOKEN"])         # the latest session (the editor may have started new ones)


if __name__ == "__main__":
    main()
