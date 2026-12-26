"""A fixed-seed sample of 100 episodes of LIBERO-PRO or LIBERO-Plus, each one built once (no model) to make sure
its files are there.

    python -m bench.sample pro bench/sets/pro100.json      with LIBERO-PRO's environment (source bench_pro.sh)
    python -m bench.sample plus bench/sets/plus100.json    with LIBERO-Plus's

PRO: 4 suites x 4 kinds of perturbation (object, swap, lan, task), 6 or 7 of the 10 tasks of each. Plus: 25 tasks per
suite, spread evenly over its seven perturbation categories. Candidates of a stratum are shuffled once with the seed
and taken in order; one that does not build is skipped and the next taken. The 2026-12-22 runs used initial state 0
for Plus and 1 for PRO (0 of libero_10_swap had been used before)."""
import json, os, random, sys, time
from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context
SEED = 20261222
BASES = ("libero_spatial", "libero_object", "libero_goal", "libero_10")

def build(job):
    suite, task = job
    try:
        from bench.libero import make
        ep = make(suite=suite, task=task, init=0, size=256, steps=50, pace=False)
        words = ep.instruction; ep.close()
        return suite, task, words, None
    except Exception as err:
        return suite, task, None, repr(err)[:200]

def strata(which):
    rng = random.Random(SEED)
    if which == "pro":
        kinds = ("object", "swap", "lan", "task")  # the four whose files this installation has
        return [((b, k), [(f"{b}_{k}", t) for t in rng.sample(range(10), 10)], 7 if i == j else 6)
                for i, b in enumerate(BASES) for j, k in enumerate(kinds)]
    sys.path.insert(0, os.environ["LIBERO_SOURCE_ROOT"])
    from libero.libero import benchmark
    cls = json.load(open(os.path.join(os.environ["LIBERO_SOURCE_ROOT"], "libero/libero/benchmark/task_classification.json")))
    out = []
    for s, b in enumerate(BASES):
        tasks = benchmark.get_benchmark_dict()[b]()
        index = {tasks.get_task(i).name: i for i in range(tasks.n_tasks)}
        cats = sorted({e["category"] for e in cls[b]})
        for c, cat in enumerate(cats):
            ids = [(b, index[e["name"]]) for e in cls[b] if e["category"] == cat and e["name"] in index]
            rng.shuffle(ids)
            out.append(((b, cat), ids[:12], 4 if (c - 4 * s) % 7 < 4 else 3))
    return out

if __name__ == "__main__":
    which, dest = sys.argv[1], sys.argv[2]
    S = strata(which)
    chosen, bad = [], []
    with ProcessPoolExecutor(8, mp_context=get_context("spawn"), max_tasks_per_child=1) as pool:
        first = list(pool.map(build, [j for _, cand, q in S for j in cand[:q]]))
        ok = {(s, t): w for s, t, w, e in first if e is None}; bad += [(s, t, e) for s, t, w, e in first if e]
        for key, cand, q in S:
            got = [j for j in cand[:q] if j in ok]
            for j in cand[q:]:
                if len(got) >= q: break
                s, t, w, e = build(j)
                if e is None: ok[j] = w; got.append(j)
                else: bad.append((s, t, e))
            chosen += [{"suite": j[0], "task": j[1], "stratum": list(key), "instruction": ok[j]} for j in got]
    json.dump({"seed": SEED, "episodes": chosen, "skipped": bad}, open(dest, "w"), indent=1)
    by = {}
    for e in chosen: by.setdefault(e["suite"], []).append(e["task"])
    print(len(chosen), "episodes;", len(bad), "skipped"); [print(" ", b) for b in bad[:12]]
    for s, t in sorted(by.items()): print(s, ",".join(str(x) for x in sorted(t)))
