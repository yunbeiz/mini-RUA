"""gate.py [--ours gpt-6-astra] [--theirs codex] [--min 200] [--gap 10] [--budget USD]
Run from the folder that holds runs/. Compares the two systems on every episode both have finished under runs/v29 and runs/v30
(same group, same set, same episode), separately for LIBERO (groups l*) and LIBERO-MAX (groups m*). Exits 1, which
stops the queue, if on either one there are at least --min pairs and ours is behind by --gap points or more, or if
everything finished here has cost more than --budget."""
import argparse, glob, json, math, sys, time
p = argparse.ArgumentParser()
p.add_argument("--ours", default="gpt-6-astra"); p.add_argument("--theirs", default="codex")
p.add_argument("--min", type=int, default=200); p.add_argument("--gap", type=float, default=10.0); p.add_argument("--budget", type=float, default=5000.0)
a = p.parse_args()
def load(f):
    try:
        return json.load(open(f))
    except Exception:
        return None
stop, parts = False, []
for bench, key in (("LIBERO", "l"), ("MAX", "m")):
    n = ours = theirs = up = down = 0; co = ct = 0.0
    for f in glob.glob(f"runs/v29/{key}[0-9]*/{a.ours}/*/t*_i*/result.json") + glob.glob(f"runs/v30/{key}[0-9]*/{a.ours}/*/t*_i*/result.json"):
        g = f.replace(f"/{a.ours}/", f"/{a.theirs}/"); x, y = load(f), load(g)
        if not x or not y:
            continue
        n += 1; ours += x["success"]; theirs += y["success"]; up += x["success"] and not y["success"]; down += y["success"] and not x["success"]
        co += x.get("cost") or 0; ct += y.get("cost") or 0
    if not n:
        continue
    gap = 100 * (ours - theirs) / n; se = 100 * math.sqrt(max(up + down - (up - down) ** 2 / n, 0)) / n
    parts.append(f"{bench}: {n} pairs, {a.ours} {ours} ({100 * ours / n:.0f}%), {a.theirs} {theirs} ({100 * theirs / n:.0f}%), gap {gap:+.1f} +-{1.96 * se:.1f}, ${co / n:.2f} vs ${ct / n:.2f}")
    stop |= n >= a.min and gap <= -a.gap
spent = sum((load(f) or {}).get("cost") or 0 for f in glob.glob("runs/v29/*/*/*/t*_i*/result.json") + glob.glob("runs/v30/*/*/*/t*_i*/result.json"))
stop |= spent >= a.budget
print(time.strftime("%H:%M", time.gmtime()), "| " + " | ".join(parts), f"| spent here ${spent:.0f} of ${a.budget:.0f}", "| STOP" if stop else "| go", flush=True)
sys.exit(1 if stop else 0)
