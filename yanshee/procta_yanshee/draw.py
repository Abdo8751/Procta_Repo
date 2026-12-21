"""On-screen overlay for the operator window (the recorded video stays clean)."""
import cv2

RED, GREEN, YELLOW, WHITE, CYAN = (0, 0, 255), (0, 200, 0), (0, 220, 255), (255, 255, 255), (255, 255, 0)


def put(img, text, y, color=WHITE, x=10, scale=0.5):
    """Text on a dark box, drawn once. (A thick black outline under thin text looks doubled with the
    OpenCV 5 font engine, because thick and thin text are no longer the same width.)"""
    (tw, th), base = cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, scale, 1)
    h, w = img.shape[:2]
    x0, y0, x1, y1 = max(0, x - 3), max(0, y - th - 3), min(w, x + tw + 3), min(h, y + base + 2)
    if x1 > x0 and y1 > y0:
        img[y0:y1, x0:x1] = (img[y0:y1, x0:x1] * 0.25).astype(img.dtype)   # darken behind the text
    cv2.putText(img, text, (x, y), cv2.FONT_HERSHEY_SIMPLEX, scale, color, 1, cv2.LINE_AA)


def overlay(frame, observations, phone_boxes, open_keys, header, lines, moving):
    img = frame.copy()
    for pb in phone_boxes:
        x1, y1, x2, y2 = [int(v) for v in pb]
        cv2.rectangle(img, (x1, y1), (x2, y2), YELLOW, 1)
    for ob in observations:
        x1, y1, x2, y2 = [int(v) for v in ob.box]
        alerting = ob.key in open_keys
        cv2.rectangle(img, (x1, y1), (x2, y2), RED if alerting else GREEN, 2 if alerting else 1)
        tag = "v%d id%d" % ob.key
        if ob.phone_near:
            tag += " PHONE"
        if ob.head_ratio is not None:
            tag += " h%+.2f" % ob.head_ratio
        if getattr(ob, "head_pitch", None) is not None:
            tag += " up%.2f" % ob.head_pitch
        put(img, tag, max(y1 - 6, 12), RED if alerting else GREEN, x=x1, scale=0.45)
    h = img.shape[0]
    put(img, header, 18, CYAN)
    if moving:
        put(img, "HEAD TURNING - frames skipped", 38, YELLOW)
    y = 58
    for line in lines[:10]:
        put(img, line, y, RED if line.startswith("ALERT") else WHITE)
        y += 18
    put(img, "GT: 1-9 seat | p phone | h head | c look-alike | e exchange", h - 26, WHITE, scale=0.42)
    put(img, "COND: o occlusion | v viewpoint | l lighting | x note  ||  q quit", h - 10, WHITE, scale=0.42)
    return img
