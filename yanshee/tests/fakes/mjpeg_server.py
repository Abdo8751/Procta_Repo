# Fake robot camera: MJPEG on :8000/stream.mjpg; frame marker follows a timed scenario
import sys, time, cv2, numpy as np
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
T0 = time.time()
def state(t):
    t = t % 60
    phone = 10 <= t < 18          # 8 s phone
    head = (30 <= t < 31.5) or (34 <= t < 35.5) or (38 <= t < 39.5) or (50 <= t < 50.4)
    return phone, head
class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        if not self.path.startswith("/stream.mjpg"): self.send_error(404); return
        self.send_response(200)
        self.send_header("Content-Type", "multipart/x-mixed-replace; boundary=FRAME"); self.end_headers()
        try:
            while True:
                t = time.time() - T0
                img = np.full((480, 640, 3), 60, np.uint8)
                p, h = state(t)
                img[0:12, 0:12] = (255 if p else 0, 255 if h else 0, 0)
                cv2.putText(img, "t=%.1f" % t, (20, 460), 0, 1, (255, 255, 255), 2)
                ok, jpg = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, 95])
                self.wfile.write(b"--FRAME\r\nContent-Type: image/jpeg\r\nContent-Length: %d\r\n\r\n" % len(jpg))
                self.wfile.write(jpg.tobytes()); self.wfile.write(b"\r\n")
                time.sleep(0.1)
        except (BrokenPipeError, ConnectionResetError): pass
ThreadingHTTPServer(("127.0.0.1", int(sys.argv[1]) if len(sys.argv) > 1 else 8000), H).serve_forever()
