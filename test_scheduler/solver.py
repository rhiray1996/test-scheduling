"""An exact method: describe every rule to the Z3 solver and ask whether N cars are enough."""

import time
from dataclasses import dataclass

import z3

from .heuristic import fewest_possible
from .problem import Problem, Slot


@dataclass(frozen=True)
class Answer:
    status: str  # "plan", "impossible" or "unknown" when time runs out
    plan: list[Slot] | None
    seconds: float


def fits(problem: Problem, cars: int, limit: float = 30) -> Answer:
    """Can every test be planned with this many cars? "impossible" is a proof, not a guess."""
    begun = time.perf_counter()
    solver = z3.Solver()
    solver.set("timeout", int(limit * 1000), "random_seed", 7)
    start = {t.id: z3.Int(f"start_{t.id}") for t in problem.tests}
    on = {(t.id, c): z3.Bool(f"test_{t.id}_on_{c}") for t in problem.tests for c in range(cars)}

    for t in problem.tests:
        solver.add(start[t.id] >= t.opens, start[t.id] + t.days <= problem.latest_finish(t))
        solver.add(z3.PbEq([(on[t.id, c], 1) for c in range(cars)], 1))
        for c in range(cars):
            solver.add(z3.Implies(on[t.id, c], start[t.id] >= problem.ready(c)))
        for a in t.after:
            before = next(x for x in problem.tests if x.id == a)
            solver.add(start[t.id] >= start[a] + before.days)

    for i, a in enumerate(problem.tests):
        for b in problem.tests[i + 1 :]:
            a_first = start[a.id] + a.days <= start[b.id]
            b_first = start[b.id] + b.days <= start[a.id]
            orders = ([] if a.destroys else [a_first]) + ([] if b.destroys else [b_first])
            never = a.destroys and b.destroys or (a.apart is not None and a.apart == b.apart)
            for c in range(cars):
                both = z3.And(on[a.id, c], on[b.id, c])
                solver.add(z3.Not(both) if never else z3.Implies(both, z3.Or(orders)))

    found = solver.check()
    seconds = time.perf_counter() - begun
    if found == z3.unsat:
        return Answer("impossible", None, seconds)
    if found == z3.unknown:
        return Answer("unknown", None, seconds)
    model = solver.model()
    plan = [
        Slot(t.id, next(c for c in range(cars) if z3.is_true(model.eval(on[t.id, c]))), model.eval(start[t.id]).as_long())
        for t in problem.tests
    ]
    return Answer("plan", plan, seconds)


def fewest_cars(problem: Problem, at_most: int, limit: float = 30) -> dict:
    """Count up from a number no plan can beat. The first count that fits is the best possible.

    If a count runs out of time, the answer is only a range.
    """
    seconds, proven = 0.0, fewest_possible(problem)
    certain = True
    for cars in range(proven, at_most + 1):
        answer = fits(problem, cars, limit)
        seconds += answer.seconds
        if answer.status == "plan":
            return {"cars": cars, "at_least": proven, "plan": answer.plan, "seconds": seconds}
        if answer.status == "unknown":
            certain = False
        elif certain:
            proven = cars + 1
    return {"cars": None, "at_least": proven, "plan": None, "seconds": seconds}
