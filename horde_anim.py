"""Make cinemagraph loop keyframes on AI Horde with cinemagraph_style.json.

AI Horde runs on volunteers' computers: this sends one request at a time, with pauses.
Usage:
  python horde_anim.py "adult woman reading by a fireplace in a stone inn" fire out_dir [seed]
Key: environment variable HORDE_API_KEY (never printed); anonymous if none.
Output: base.webp, key_01..N.webp, run.json (prompt, seed, model, settings).
Join frames at 24 fps in DaVinci Resolve Free / CapCut / ffmpeg (crossfade end to start).
"""
import base64, json, os, sys, time, urllib.error, urllib.request

API = "https://aihorde.net/api/v2"
HERE = os.path.dirname(os.path.abspath(__file__))
STYLE = json.load(open(os.path.join(HERE, "cinemagraph_style.json"), encoding="utf-8"))

HEAD = {"apikey": os.environ.get("HORDE_API_KEY") or "0000000000",
        "Client-Agent": "still-to-loop:1:anonymous", "User-Agent": "still-to-loop/1.0",
        "Content-Type": "application/json"}


def call(method, path, body=None):
    req = urllib.request.Request(API + path, method=method, headers=HEAD,
                                 data=json.dumps(body).encode() if body else None)
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        sys.exit(f"Horde {e.code}: {e.read().decode(errors='replace')[:300]}")


def generate(prompt, seed, src=None):
    pos, neg = STYLE["prompt"].split(" ### ")
    params = dict(STYLE["params"], seed=str(seed), n=1)
    body = {"prompt": pos.replace("{p}", prompt) + " ### " + neg.replace("{np}", ""),
            "params": params, "models": [STYLE["model"]], "nsfw": False, "r2": True}
    if src:
        body["source_image"] = base64.b64encode(src).decode()
        body["source_processing"] = "img2img"
        params["denoising_strength"] = STYLE["anim"]["denoising_strength_img2img"]
    job = call("POST", "/generate/async", body)["id"]
    while not call("GET", f"/generate/check/{job}")["done"]:
        time.sleep(10)  # gentle polling
    url = call("GET", f"/generate/status/{job}")["generations"][0]["img"]
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "still-to-loop/1.0"}), timeout=120) as r:
        return r.read()


def main():
    prompt, motion, out = sys.argv[1], sys.argv[2], sys.argv[3]
    seed = int(sys.argv[4]) if len(sys.argv) > 4 else 424242
    os.makedirs(out, exist_ok=True)
    if os.path.exists(os.path.join(out, "run.json")):
        sys.exit("out_dir already has a run; pick a new folder (keep one version back).")
    move = STYLE["motion_presets"].get(motion, motion)
    base = generate(prompt, seed)
    open(os.path.join(out, "base.webp"), "wb").write(base)
    for i in range(1, STYLE["anim"]["keyframes"] + 1):
        time.sleep(20)  # one at a time, with pauses
        frame = generate(f"{prompt}, {move}, moment {i}", seed, base)
        open(os.path.join(out, f"key_{i:02}.webp"), "wb").write(frame)
    json.dump({"prompt": prompt, "motion": move, "seed": seed, "style": STYLE},
              open(os.path.join(out, "run.json"), "w", encoding="utf-8"), indent=1)
    print("done:", out)


if __name__ == "__main__":
    main()
