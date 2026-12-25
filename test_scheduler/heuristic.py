"""A fast method: estimate the cars needed, order the tests, then place them one by one."""

import random

from .problem import Problem, Slot, Test


def fewest_possible(problem: Problem) -> int:
    """A number of cars that no valid plan can beat."""
    groups: dict[str, int] = {}
    for t in problem.tests:
        if t.apart:
            groups[t.apart] = groups.get(t.apart, 0) + 1
    work = sum(t.days for t in problem.tests)
    cars = 0
    while work > 0:
        room = problem.deadline - problem.ready(cars)
        if room <= 0:
            break
        work -= room
        cars += 1
    return max(1, cars, sum(t.destroys for t in problem.tests), *groups.values())


def urgency(problem: Problem) -> dict[int, float]:
    """Latest day each test can start without making itself or a later test late."""
    followers: dict[int, list[Test]] = {}
    for t in problem.tests:
        for a in t.after:
            followers.setdefault(a, []).append(t)
    latest: dict[int, float] = {}

    def start(t: Test) -> float:
        if t.id not in latest:
            limit = min([problem.latest_finish(t)] + [start(f) for f in followers.get(t.id, [])])
            latest[t.id] = limit - t.days
        return latest[t.id]

    for t in problem.tests:
        start(t)
    return latest


def place(problem: Problem, rank: dict[int, float], cars: int) -> list[Slot] | None:
    """Place tests in rank order, each on the car where it fits best. None if one does not fit."""
    tests = {t.id: t for t in problem.tests}
    busy: list[list[tuple[int, int]]] = [[] for _ in range(cars)]
    groups: list[set[str]] = [set() for _ in range(cars)]
    destroyed = [False] * cars
    end: dict[int, int] = {}
    plan: list[Slot] = []
    waiting = set(tests)
    while waiting:
        free = [i for i in waiting if all(a in end for a in tests[i].after)]
        # Tests that destroy a car go last, so they never block other work.
        t = tests[min(free, key=lambda i: (tests[i].destroys, rank[i], i))]
        earliest = max([t.opens] + [end[a] for a in t.after])
        best = None
        for car in range(cars):
            if destroyed[car] or (t.apart and t.apart in groups[car]):
                continue
            begin = max(earliest, problem.ready(car))
            gap = begin
            for s, e in busy[car]:
                if not t.destroys and begin + t.days <= s:
                    break
                begin = max(begin, e)
                gap = begin - e if e <= begin else 0
            if begin + t.days <= problem.latest_finish(t) and (best is None or (begin, gap) < best[:2]):
                best = (begin, gap, car)
        if best is None:
            return None
        begin, _, car = best
        busy[car] = sorted(busy[car] + [(begin, begin + t.days)])
        if t.apart:
            groups[car].add(t.apart)
        destroyed[car] = t.destroys
        end[t.id] = begin + t.days
        plan.append(Slot(t.id, car, begin))
        waiting.remove(t.id)
    return plan


def solve(problem: Problem, tries: int = 300, seed: int = 0) -> list[Slot] | None:
    """Start from the estimate and add a car only when no order of tests fits."""
    base = urgency(problem)
    days = {t.id: t.days for t in problem.tests}
    if any(s < t.opens for t, s in ((t, base[t.id]) for t in problem.tests)):
        return None
    for cars in range(fewest_possible(problem), len(problem.tests) + 1):
        rng = random.Random(seed)
        for attempt in range(tries):
            wobble = 0 if attempt < 3 else 25 * attempt / tries
            weight = (0.5, 0.0, 1.5)[attempt % 3]
            rank = {i: base[i] - weight * days[i] + rng.uniform(-wobble, wobble) for i in base}
            plan = place(problem, rank, cars)
            if plan:
                return plan
    return None
