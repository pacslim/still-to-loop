"""img2img motion keyframes from an EXISTING still on AI Horde.
One request at a time, with pauses. Variants are later composited only inside a head/hair mask.
Usage: python horde_keys_from_still.py still.webp out_dir "subject prompt" "motion 1|motion 2|motion 3" [denoise] [model]
"""
import base64, json, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from horde_anim import call, HEAD  # reuse key handling (never printed)
import urllib.request

src, out, subject, motions = sys.argv[1:5]
den = float(sys.argv[5]) if len(sys.argv) > 5 else 0.4
model = sys.argv[6] if len(sys.argv) > 6 else "AlbedoBase XL (SDXL)"
os.makedirs(out, exist_ok=True)
if os.path.exists(os.path.join(out, "run.json")):
    sys.exit("out_dir already has a run; pick a new folder.")
img = base64.b64encode(open(src, "rb").read()).decode()
neg = "different person, changed face, deformed, extra fingers, text, watermark, blurry, young, teen"
for i, m in enumerate(motions.split("|"), 1):
    body = {"prompt": f"{subject}, {m}, same person, same pose, same lighting ### {neg}",
            "params": {"sampler_name": "k_euler_a", "cfg_scale": 6, "steps": 25, "seed": "20261213",
                       "denoising_strength": den, "width": 768, "height": 1344, "n": 1},
            "models": [model], "nsfw": False, "r2": True,
            "source_image": img, "source_processing": "img2img"}
    job = call("POST", "/generate/async", body)["id"]
    while not call("GET", f"/generate/check/{job}")["done"]:
        time.sleep(10)
    url = call("GET", f"/generate/status/{job}")["generations"][0]["img"]
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "still-to-loop/1.0"}), timeout=120) as r:
        open(os.path.join(out, f"key_{i:02}.webp"), "wb").write(r.read())
    print("key", i, "ok", flush=True)
    time.sleep(20)
json.dump({"src": src, "subject": subject, "motions": motions, "denoise": den, "model": model},
          open(os.path.join(out, "run.json"), "w", encoding="utf-8"), indent=1)
print("done", out)
