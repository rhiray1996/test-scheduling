"""Plans the website shows: the same tests under different deadlines and factory speeds."""

import json
from pathlib import Path

from joblib import Parallel, delayed

from .heuristic import fewest_possible, solve
from .problem import broken_rules, cars_used, make_problem
from .solver import fewest_cars, fits

OUT = Path(__file__).parents[1] / "results" / "scenarios.json"
SIZES = {18: 22, 24: 1012, 36: 1012}  # number of tests: seed
DEADLINES = [40, 45, 50, 60]
RATES = [2, 4, 6]
LIMIT = 10  # seconds for each number of cars


def tidy(problem, plan) -> list[list[int]]:
    """[test, car, start], with cars numbered from the top in the order they are first used."""
    if not plan:
        return []
    first = {}
    for s in sorted(plan, key=lambda s: (s.car, s.start)):
        first.setdefault(s.car, len(first))
    return [[s.test, first[s.car], s.start] for s in sorted(plan, key=lambda s: (first[s.car], s.start))]


def one(size: int, seed: int, deadline: int, rate: int) -> dict:
    problem = make_problem(size, seed, deadline, rate)
    quick = solve(problem)
    if quick:
        at_most, status = cars_used(quick), "plan"
    else:
        # More cars never hurt, so if all the cars built in time are not enough, nothing is.
        at_most = min(size, sum(problem.ready(c) < deadline for c in range(size)))
        status = fits(problem, at_most, LIMIT).status
    exact = fewest_cars(problem, at_most, LIMIT) if status == "plan" else {"plan": None, "at_least": None, "seconds": 0.0}
    for plan in (quick, exact["plan"]):
        if plan and broken_rules(problem, plan):
            raise ValueError(broken_rules(problem, plan))
    return {
        "size": size, "deadline": deadline, "rate": rate, "estimate": fewest_possible(problem),
        "at_least": exact["at_least"], "possible": status, "solver_seconds": round(exact["seconds"], 1),
        "heuristic": tidy(problem, quick), "solver": tidy(problem, exact["plan"]),
    }


def main() -> dict:
    rows = Parallel(n_jobs=4)(delayed(one)(n, s, d, r) for n, s in SIZES.items() for d in DEADLINES for r in RATES)
    tests = {
        n: [{"name": t.name, "days": t.days, "after": list(t.after), "destroys": t.destroys} for t in make_problem(n, s).tests]
        for n, s in SIZES.items()
    }
    result = {"tests": tests, "plans": rows}
    OUT.write_text(json.dumps(result, separators=(",", ":")) + "\n", encoding="utf-8")
    return result


if __name__ == "__main__":
    for p in main()["plans"]:
        cars = lambda plan: len({s[1] for s in plan}) or None
        print(p["size"], p["deadline"], p["rate"], "estimate", p["estimate"], "heuristic", cars(p["heuristic"]), "solver", cars(p["solver"]), "at least", p["at_least"], p["possible"], p["solver_seconds"])
