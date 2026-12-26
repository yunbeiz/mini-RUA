"""gate2.py [--min 200] [--gap 10] [--budget USD]
Run from the minirua folder. Compares mini-RUA in its current configuration (loop + goal step + finish check,
runs/v32/*/spec) with Codex on every episode both have finished, separately for LIBERO and LIBERO-MAX. Exits 1, which
stops the queue, if on either one there are at least --min pairs and ours is behind by --gap points or more, or if
everything finished here since the full test began has cost more than --budget."""
import argparse, glob, json, math, os, sys, time
p = argparse.ArgumentParser()
p.add_argument("--min", type=int, default=200); p.add_argument("--gap", type=float, default=10.0); p.add_argument("--budget", type=float, default=7000.0)
a = p.parse_args()
THEIRS = {"x2": "v29/l1", "c2": "v30/l2", "s3": "v30/l3", "s4": "v30/l4", "s5": "v30/l5", "sm2": "v30/m2"}
def load(f):
    try:
        return json.load(open(f))
    except Exception:
        return None
tally = {"LIBERO": [0, 0, 0, 0, 0, 0.0, 0.0], "MAX": [0, 0, 0, 0, 0, 0.0, 0.0]}
for f in glob.glob("runs/v32/*/spec/*/t*_i*/result.json"):
    grp, _, name, ep = f.split("/")[2:6]
    if grp not in THEIRS:
        continue
    bench = "MAX" if name.startswith("max_") or grp == "sm2" else "LIBERO"
    their = "v30/m1" if name.startswith("max_") else THEIRS[grp]
    g = f"runs/{their}/codex/{name.replace('max_', '')}/{ep}/result.json"
    x, y = load(f), load(g) if os.path.exists(g) else None
    if not x or not y:
        continue
    t = tally[bench]; t[0] += 1; t[1] += x["success"]; t[2] += y["success"]; t[3] += x["success"] and not y["success"]; t[4] += y["success"] and not x["success"]
    t[5] += x.get("cost") or 0; t[6] += y.get("cost") or 0
stop, parts = False, []
for bench, (n, ours, theirs, up, down, co, ct) in tally.items():
    if not n:
        continue
    gap = 100 * (ours - theirs) / n; se = 100 * math.sqrt(max(up + down - (up - down) ** 2 / n, 0)) / n
    parts.append(f"{bench}: {n} pairs, mini-RUA {ours} ({100 * ours / n:.0f}%), codex {theirs} ({100 * theirs / n:.0f}%), gap {gap:+.1f} +-{1.96 * se:.1f}, ${co / n:.2f} vs ${ct / n:.2f}")
    stop |= n >= a.min and gap <= -a.gap
spent = sum((load(f) or {}).get("cost") or 0 for v in ("v29", "v30", "v31", "v32") for f in glob.glob(f"runs/{v}/*/*/*/t*_i*/result.json"))
stop |= spent >= a.budget
print(time.strftime("%H:%M", time.gmtime()), "| " + " | ".join(parts), f"| spent here ${spent:.0f} of ${a.budget:.0f}", "| STOP" if stop else "| go", flush=True)
sys.exit(1 if stop else 0)
