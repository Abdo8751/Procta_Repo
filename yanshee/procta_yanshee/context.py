"""
Exam context (from the original PROCTA): the rules of THIS room, used only by B2 and B3.

Some behaviour cannot be judged without context: a head turn towards the wall clock or the board is
normal, a head turn towards the neighbour is worth a look; the invigilator walking past is not a
student. exam_context.json says which is which, per robot view. It never turns an observation into
a misconduct judgement - it only decides whether it is worth the invigilator's time.

exam_context.json (copy exam_context_example.json; view keys are the view numbers, "default" for all):
  {
    "exam": "PROCTA mock exam",
    "views": {
      "default": {"allowed_look_sides": [], "ignore_zones": []},
      "1": {"allowed_look_sides": ["left"], "allowed_look_reason": "wall clock",
            "ignore_zones": [[0.0, 0.0, 0.15, 1.0]], "ignore_reason": "invigilator desk"}
    }
  }
  allowed_look_sides  image side(s) a head may turn to without counting: "left" / "right"
                      (as seen in the camera image: right = the nose moves to the right edge)
  ignore_zones        [x0, y0, x1, y1] as fractions of the image (0..1); a person whose box centre is
                      inside is not a student (invigilator desk, door, corridor) and is ignored
Without the file, B2/B3 behave exactly as before.
"""
import json
from pathlib import Path


class ExamContext:
    def __init__(self, data=None):
        data = data or {}
        self.exam = data.get("exam", "")
        self.views = {str(k): v for k, v in (data.get("views") or {}).items()}

    @classmethod
    def load(cls, path):
        """The context file, or None if it does not exist."""
        if not path or not Path(path).exists():
            return None
        return cls(json.loads(Path(path).read_text(encoding="utf-8")))

    def to_dict(self):
        return {"exam": self.exam, "views": self.views}

    def _view(self, view):
        v = dict(self.views.get("default", {}))
        v.update(self.views.get(str(view), {}))
        return v

    def ignored(self, view, box, frame_w, frame_h):
        """Reason string if a person at `box` must be ignored in this view (not a student), else ''."""
        v = self._view(view)
        if not frame_w or not frame_h:
            return ""
        cx, cy = (box[0] + box[2]) / 2.0 / frame_w, (box[1] + box[3]) / 2.0 / frame_h
        for z in v.get("ignore_zones", []):
            if z[0] <= cx <= z[2] and z[1] <= cy <= z[3]:
                return v.get("ignore_reason", "ignore zone")
        return ""

    def look_allowed(self, view, deviation):
        """True if a head deviation (head_ratio - baseline; + = nose towards the image's right) points
        to a side where looking is allowed in this view (clock, board ...)."""
        side = "right" if deviation > 0 else "left"
        return side in self._view(view).get("allowed_look_sides", [])
