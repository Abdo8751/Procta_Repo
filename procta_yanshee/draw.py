"""On-screen overlay for the operator window (the recorded video stays clean)."""
import cv2

RED, GREEN, YELLOW, WHITE, CYAN = (0, 0, 255), (0, 200, 0), (0, 220, 255), (255, 255, 255), (255, 255, 0)


def put(img, text, y, color=WHITE, x=10, scale=0.5):
    cv2.putText(img, text, (x, y), cv2.FONT_HERSHEY_SIMPLEX, scale, (0, 0, 0), 3)
    cv2.putText(img, text, (x, y), cv2.FONT_HERSHEY_SIMPLEX, scale, color, 1)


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
