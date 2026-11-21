"""Screenshots of the phone dashboard at iPhone size (390 x 844) - dev tool, needs Playwright:

  pip install playwright && python -m playwright install chromium     (not in requirements.txt)
  python scripts/phone_screenshots.py              ->  results/phone_screens/*.png

Runs its own server on a throw-away session in a temp folder (port 8011), so nothing touches real sessions.
Shots: 1 empty state, 2 one alert, 3 five mixed alerts, 4 an expanded list card, 5 the same in dark mode,
6 the laptop's QR page.
"""

import os
import sys
import tempfile
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

PORT = 8011
os.environ["PROCTA_DASHBOARD_URL"] = f"http://127.0.0.1:{PORT}"

from procta.dashboard import client  # noqa: E402
from procta.dashboard.frames import FrameBuffer  # noqa: E402
from procta.dashboard.server import create_app  # noqa: E402
from procta.dashboard.store import Store  # noqa: E402
from procta.temporal import Alert  # noqa: E402
import fake_alerts as F  # noqa: E402


def push(token, i, age_s=0):
    r, c, ev, kind, conf, ratio = F.DEMO[i]
    fb = FrameBuffer(seconds=8, height=480)
    for j in range(25):
        fb.push(j / 8, F.draw(j / 8, (r, c), kind, j / 24))
    seat = f"R{r}S{c}" + (f"+R{r}S{c + 1}" if kind == "exchange" else "")
    a = Alert(seat, ev, 3.0 + 9 * i, 9.0 * i, conf, ratio)
    p = client.packet_from_alert(a, "demo", point="front", grid=(F.ROWS, F.COLS))
    client.push_alert(token, p, fb.snapshot(0, 3, F.box_of(r, c, kind == "exchange"), f"{seat} {p['event_name'].lower()}"),
                      key=i + 1)
    client.flush()


def main():
    from playwright.sync_api import sync_playwright
    from werkzeug.serving import make_server
    out = ROOT / "results" / "phone_screens"
    out.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="procta_phone_"))
    store = Store(tmp)
    token = store.create_session("Room B204")
    url = f"http://127.0.0.1:{PORT}/s/{token}"
    app = create_app(tmp, token=token, url=url)
    srv = make_server("127.0.0.1", PORT, app, threaded=True)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    app.config["STORE"].version                         # noqa: B018 (server ready)
    shots, widths = [], []
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        iphone = {**pw.devices["iPhone 13"]}
        for scheme in ("light", "dark"):
            ctx = b.new_context(**iphone, color_scheme=scheme)
            pg = ctx.new_page()
            if scheme == "light":
                pg.goto(url)
                pg.wait_for_selector(".empty")
                shots.append(("1_empty", pg.screenshot(path=str(out / "1_empty.png"))))
                push(token, 0)
                pg.wait_for_selector(".hero", timeout=8000)
                time.sleep(0.6)
                pg.screenshot(path=str(out / "2_one_alert.png"))
                for i in (1, 2, 3, 4):
                    push(token, i)
                    time.sleep(0.3)
                time.sleep(1.0)
                pg.locator('.item [data-act="ok"]').nth(1).tap()            # mixed: one OK, one ignored
                time.sleep(0.4)
                pg.locator('.item [data-act="ignore"]').nth(2).tap()
                time.sleep(0.4)
                pg.locator("#undo").wait_for()
                pg.locator('.seg button[data-filter="all"]').tap()
                time.sleep(0.5)
                pg.evaluate("window.scrollTo(0, 0)")
                time.sleep(0.3)
                pg.screenshot(path=str(out / "3_five_alerts.png"))
                pg.screenshot(path=str(out / "3_five_alerts_full.png"), full_page=True)
                pg.locator(".item.pending[data-expand] .thumb").first.tap()
                pg.wait_for_selector(".item.open")
                time.sleep(0.5)
                pg.locator(".item.open").scroll_into_view_if_needed()
                pg.screenshot(path=str(out / "4_expanded_card.png"))
                pg.set_viewport_size({"width": 360, "height": 780})           # narrowest phones
                time.sleep(0.3)
                sw = pg.evaluate("document.documentElement.scrollWidth")
                widths.append(sw)
            else:
                pg.goto(url)
                pg.wait_for_selector(".hero")
                pg.locator('.seg button[data-filter="all"]').tap()
                time.sleep(0.6)
                pg.screenshot(path=str(out / "5_dark_mode.png"))
                pg.screenshot(path=str(out / "5_dark_mode_full.png"), full_page=True)
            ctx.close()
        lap = b.new_context(viewport={"width": 1100, "height": 900})
        hp = lap.new_page()
        hp.goto(f"http://127.0.0.1:{PORT}/host")
        hp.screenshot(path=str(out / "6_laptop_qr_page.png"))
        b.close()
    srv.shutdown()
    width_ok = all(w <= 360 for w in widths)
    print(f"page width at a 360 px screen: {widths} px -> {'no horizontal scroll' if width_ok else 'SCROLLS SIDEWAYS'}")
    print(f"screenshots -> {out}")
    for p in sorted(out.glob("*.png")):
        print("  ", p.name)
    return width_ok


if __name__ == "__main__":
    main()
