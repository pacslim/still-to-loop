"""One still image per seed on AI Horde (reuses horde_anim settings). Usage: horde_still.py "prompt" out_dir seed1 [seed2 ...]"""
import os, sys, time, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import horde_anim as h
if os.environ.get("HORDE_MODEL"):
    h.STYLE["model"] = os.environ["HORDE_MODEL"]
prompt, out, seeds = sys.argv[1], sys.argv[2], sys.argv[3:]
os.makedirs(out, exist_ok=True)
for i, s in enumerate(seeds):
    if i: time.sleep(20)
    p = os.path.join(out, f"opt_{s}.webp")
    if os.path.exists(p):
        continue
    open(p, "wb").write(h.generate(prompt, int(s)))
    json.dump({"prompt": prompt, "seed": s, "model": h.STYLE["model"], "params": h.STYLE["params"]}, open(p + ".json", "w"), indent=1)
print("done")
