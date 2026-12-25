"""The planning problem: run every test before the deadline with as few prototype cars as possible.

All data is made up. The rules are common ones for any shared, expensive test equipment.
"""

import random
from dataclasses import dataclass

WEEK = 7


@dataclass(frozen=True)
class Test:
    id: int
    name: str
    days: int
    after: tuple[int, ...] = ()  # tests that must finish first
    opens: int = 0  # first day it may start, for example when the cold season begins
    closes: int | None = None  # day it must be finished by
    destroys: bool = False  # nothing can follow on the same car
    apart: str | None = None  # tests in the same group need different cars


@dataclass(frozen=True)
class Problem:
    tests: tuple[Test, ...]
    deadline: int
    cars_per_week: int

    def ready(self, car: int) -> int:
        """Day the car leaves the factory."""
        return car // self.cars_per_week * WEEK

    def latest_finish(self, test: Test) -> int:
        return self.deadline if test.closes is None else min(test.closes, self.deadline)


@dataclass(frozen=True)
class Slot:
    test: int
    car: int
    start: int


def cars_used(plan: list[Slot]) -> int:
    return len({s.car for s in plan})


def broken_rules(problem: Problem, plan: list[Slot]) -> list[str]:
    """Every rule the plan breaks. Both methods are checked with this, and neither one uses it."""
    tests = {t.id: t for t in problem.tests}
    if sorted(s.test for s in plan) != sorted(tests):
        return ["every test must be planned exactly once"]
    slot = {s.test: s for s in plan}
    end = {i: slot[i].start + tests[i].days for i in tests}
    errors = []
    for t in problem.tests:
        s = slot[t.id]
        if s.start < problem.ready(s.car):
            errors.append(f"{t.name} starts before its car is built")
        if s.start < t.opens or end[t.id] > problem.latest_finish(t):
            errors.append(f"{t.name} is outside its allowed dates")
        errors += [f"{t.name} starts before {tests[a].name} ends" for a in t.after if s.start < end[a]]
        for o in problem.tests:
            if o.id == t.id or slot[o.id].car != s.car:
                continue
            if o.id > t.id and s.start < end[o.id] and slot[o.id].start < end[t.id]:
                errors.append(f"{t.name} and {o.name} overlap on one car")
            if t.destroys and slot[o.id].start >= s.start:
                errors.append(f"{o.name} follows {t.name}, which destroys the car")
            if o.id > t.id and t.apart and t.apart == o.apart:
                errors.append(f"{t.name} and {o.name} must use different cars")
    return errors


KINDS = [
    # name, how common, shortest, longest, destroys, group that needs different cars
    ("Brakes", 4, 7, 15, False, None),
    ("Handling", 4, 8, 16, False, None),
    ("Noise", 3, 4, 9, False, None),
    ("Electronics", 4, 9, 18, False, None),
    ("Durability", 2, 14, 22, False, "durability"),
    ("Corrosion", 2, 16, 26, False, "corrosion"),
    ("Cold weather", 2, 8, 13, False, None),
    ("Crash", 1, 1, 2, True, None),
]
COLD_SEASON = (10, 38)


def make_problem(size: int, seed: int, deadline: int = 45, cars_per_week: int | None = None) -> Problem:
    """A random, made-up set of tests."""
    rng = random.Random(seed)
    tests: list[Test] = []
    counts: dict[str, int] = {}
    for i in range(size):
        name, _, low, high, destroys, apart = rng.choices(KINDS, [k[1] for k in KINDS])[0]
        counts[name] = counts.get(name, 0) + 1
        earlier = [t for t in tests if not t.destroys and t.days <= 10 and not t.after and t.name[:4] != "Cold"]
        after = (rng.choice(earlier).id,) if earlier and name != "Corrosion" and rng.random() < 0.4 else ()
        opens, closes = COLD_SEASON if name == "Cold weather" else (0, None)
        tests.append(Test(i, f"{name} {counts[name]}", rng.randint(low, high), after, opens, closes, destroys, apart))
    return Problem(tuple(tests), deadline, cars_per_week or max(2, size // 6))
