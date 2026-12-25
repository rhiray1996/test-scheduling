"""Compare the heuristic with the solver on many made-up plans, and save the numbers."""

import json
import time
from pathlib import Path

from joblib import Parallel, delayed

from .heuristic import fewest_possible, solve
from .problem import broken_rules, cars_used, make_problem
from .solver import fewest_cars

OUT = Path(__file__).parents[1] / "results" / "benchmark.json"
SIZES = [12, 18, 24, 30, 36, 42]
PLANS = 20
LIMIT = 20  # seconds for each number of cars


def one(size: int, seed: int) -> dict:
    problem = make_problem(size, 1000 + seed)
    begun = time.perf_counter()
    quick = solve(problem)
    quick_seconds = time.perf_counter() - begun
    used = cars_used(quick)
    exact = fewest_cars(problem, used, LIMIT)
    broken = broken_rules(problem, quick) + (broken_rules(problem, exact["plan"]) if exact["plan"] else [])
    if broken:
        raise ValueError(broken)
    best = min(used, exact["cars"] or used)
    return {
        "size": size,
        "seed": 1000 + seed,
        "estimate": fewest_possible(problem),
        "heuristic": used,
        "solver": exact["cars"],
        "at_least": exact["at_least"],
        "proven": exact["at_least"] == best,
        "heuristic_seconds": round(quick_seconds, 4),
        "solver_seconds": round(exact["seconds"], 2),
    }


def main() -> list[dict]:
    rows = Parallel(n_jobs=6)(delayed(one)(size, seed) for size in SIZES for seed in range(PLANS))
    OUT.write_text(json.dumps({"limit": LIMIT, "plans": rows}, indent=1) + "\n", encoding="utf-8")
    return rows


if __name__ == "__main__":
    rows = main()
    for size in SIZES:
        r = [x for x in rows if x["size"] == size]
        median = lambda key: sorted(x[key] for x in r)[len(r) // 2]
        print(
            f"{size} tests: heuristic best possible {sum(x['proven'] and x['heuristic'] == x['at_least'] for x in r)}/{len(r)},",
            f"solver better {sum(bool(x['solver']) and x['solver'] < x['heuristic'] for x in r)}, unproven {sum(not x['proven'] for x in r)},",
            f"seconds {median('heuristic_seconds')} vs {median('solver_seconds')} (longest {max(x['solver_seconds'] for x in r)})",
        )
