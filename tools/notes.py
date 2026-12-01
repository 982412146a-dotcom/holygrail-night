import json, os, sys

here = os.path.dirname(os.path.abspath(__file__))
notes = json.load(open(os.path.join(here, os.pardir, "patch", "notes.json"), encoding="utf-8"))
key = sys.argv[1].strip() if len(sys.argv) > 1 else "default"
print(notes.get(key) or notes.get("default") or "圣杯满溢之夜 资源包")
