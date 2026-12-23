"""Run AI Horde image jobs that reuse a saved Horde style (model, sampler, steps, size).

Usage:
    python horde_jobs.py <jobs.json> <out_dir> [--only name1,name2] [--pause 20]

jobs.json is a list of jobs:
    {"name": "vance", "style": "<horde style id>", "subject": "...", "negative": "...",
     "seed": 20261216, "template": "<optional prompt template with {p} and {np}>"}

The style is read from the public styles API. Its prompt template is used unless the job
gives its own "template" (handy when the style hard-codes clothes that do not fit the
character). Jobs run one at a time with a pause between them (free community service).
The API key is read from HORDE_API_KEY and never printed.
An existing output file is kept as <name>_prev.webp (then _prev2, _prev3, ...) before it is replaced; nothing is deleted.
"""
import json
import os
import sys
import time
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import horde_anim as h  # noqa: E402

UA = {"User-Agent": "still-to-loop/1.0"}


def get_style(style_id, cache={}):
    """A Horde style id, or "local:<file.json>#<style name>" for a style kept only in a local file
    (fields: prompt, models, sampler, cfg, steps, w, h), e.g. before it exists on the account."""
    if style_id not in cache:
        if style_id.startswith("local:"):
            path, _, name = style_id[6:].partition("#")
            s = [x for x in json.load(open(path, encoding="utf-8")) if x["name"] == name][0]
            models = s["models"] if isinstance(s["models"], list) else [s["models"]]
            cache[style_id] = {"prompt": s["prompt"], "models": models,
                               "params": {"sampler_name": s["sampler"], "cfg_scale": float(s["cfg"]), "steps": int(s["steps"]),
                                          "width": int(s["w"]), "height": int(s["h"]), "clip_skip": 1},
                               "nsfw": bool(s.get("nsfw", False))}
        else:
            req = urllib.request.Request("https://aihorde.net/api/v2/styles/image/" + style_id, headers=UA)
            with urllib.request.urlopen(req, timeout=60) as r:
                cache[style_id] = json.loads(r.read().decode("utf-8"))
    return cache[style_id]


def build_body(job):
    st = get_style(job["style"])
    template = job.get("template") or st["prompt"]
    pos, _, neg = template.partition("###")
    prompt = pos.strip().replace("{p}", job["subject"]) + " ### " + neg.strip().replace("{np}", job.get("negative", ""))
    params = dict(st.get("params") or {})
    params.update({"n": 1, "karras": True, "seed": str(job.get("seed", 424242))})
    params.update(job.get("params", {}))
    body = {"prompt": prompt, "params": params, "models": job.get("models") or st.get("models") or [],
            "nsfw": bool(job.get("nsfw", st.get("nsfw", False))), "r2": True}
    body["censor_nsfw"] = not body["nsfw"]
    if job.get("source"):  # img2img: keep face/outfit, change pose/mood ("denoise" 0.3-0.7)
        import base64
        body["source_image"] = base64.b64encode(open(job["source"], "rb").read()).decode()
        body["source_processing"] = "img2img"
        params["denoising_strength"] = float(job.get("denoise", 0.5))
    return body


def run(job, out_dir):
    body = build_body(job)
    jid = h.call("POST", "/generate/async", body)["id"]
    t0 = time.time()
    while not h.call("GET", "/generate/check/" + jid)["done"]:
        time.sleep(10)
        if time.time() - t0 > 900:
            raise TimeoutError(job["name"] + " took longer than 15 minutes")
    g = h.call("GET", "/generate/status/" + jid)["generations"][0]
    out = os.path.join(out_dir, job["name"] + ".webp")
    if os.path.exists(out):
        n, prev = 1, os.path.join(out_dir, job["name"] + "_prev.webp")
        while os.path.exists(prev):
            n += 1
            prev = os.path.join(out_dir, job["name"] + "_prev%d.webp" % n)
        os.rename(out, prev)
    with urllib.request.urlopen(urllib.request.Request(g["img"], headers=UA), timeout=120) as r:
        open(out, "wb").write(r.read())
    return out, g.get("model"), g.get("seed"), round(time.time() - t0)


def main():
    args = sys.argv[1:]
    if len(args) < 2:
        print(__doc__)
        sys.exit(1)
    jobs = json.load(open(args[0], encoding="utf-8"))
    out_dir = args[1]
    only = None
    pause = 20
    if "--only" in args:
        only = set(args[args.index("--only") + 1].split(","))
    if "--pause" in args:
        pause = int(args[args.index("--pause") + 1])
    os.makedirs(out_dir, exist_ok=True)
    first = True
    for job in jobs:
        if only and job["name"] not in only:
            continue
        if not first:
            time.sleep(pause)
        first = False
        out, model, seed, secs = run(job, out_dir)
        print("ok", job["name"], model, "seed", seed, str(secs) + "s", out, flush=True)


if __name__ == "__main__":
    main()
