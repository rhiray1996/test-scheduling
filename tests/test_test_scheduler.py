import pytest

from test_scheduler.heuristic import fewest_possible, solve
from test_scheduler.problem import Problem, Slot, Test, broken_rules, cars_used, make_problem
from test_scheduler.solver import fewest_cars, fits

Test.__test__ = False  # it is a planned test, not a pytest class


def problem(*tests, deadline=30, per_week=2):
    return Problem(tests, deadline, per_week)


@pytest.mark.parametrize(
    "tests, plan, message",
    [
        ((Test(0, "A", 5), Test(1, "B", 5)), [Slot(0, 0, 0), Slot(1, 0, 3)], "overlap"),
        ((Test(0, "A", 5), Test(1, "B", 5, after=(0,))), [Slot(0, 0, 0), Slot(1, 1, 3)], "before A ends"),
        ((Test(0, "A", 1, destroys=True), Test(1, "B", 5)), [Slot(0, 0, 0), Slot(1, 0, 2)], "destroys"),
        ((Test(0, "A", 5, apart="g"), Test(1, "B", 5, apart="g")), [Slot(0, 0, 0), Slot(1, 0, 5)], "different cars"),
        ((Test(0, "A", 5, opens=9),), [Slot(0, 0, 0)], "allowed dates"),
        ((Test(0, "A", 5),), [Slot(0, 2, 0)], "before its car is built"),
        ((Test(0, "A", 5),), [], "exactly once"),
    ],
)
def test_checker_finds_each_broken_rule(tests, plan, message):
    assert any(message in e for e in broken_rules(problem(*tests), plan))


def test_checker_accepts_a_good_plan():
    tests = (Test(0, "A", 5), Test(1, "B", 5, after=(0,)), Test(2, "C", 1, destroys=True))
    assert broken_rules(problem(*tests), [Slot(0, 0, 0), Slot(1, 0, 5), Slot(2, 0, 10)]) == []


@pytest.mark.parametrize("seed", range(25))
@pytest.mark.parametrize("size", [8, 16, 32])
def test_heuristic_plans_are_always_valid(size, seed):
    p = make_problem(size, seed)
    plan = solve(p, tries=40)
    assert plan and broken_rules(p, plan) == []
    assert cars_used(plan) >= fewest_possible(p)


def test_two_crash_tests_need_two_cars():
    p = problem(Test(0, "A", 1, destroys=True), Test(1, "B", 1, destroys=True))
    assert fewest_possible(p) == cars_used(solve(p)) == 2


def test_impossible_problem_has_no_plan():
    assert solve(problem(Test(0, "A", 40))) is None


def test_same_input_gives_the_same_plan():
    p = make_problem(24, 3)
    assert solve(p) == solve(p)


@pytest.mark.parametrize("seed", range(8))
def test_solver_plans_are_valid_and_never_worse(seed):
    p = make_problem(10, seed)
    used = cars_used(solve(p))
    best = fewest_cars(p, used)
    assert broken_rules(p, best["plan"]) == []
    assert best["at_least"] <= best["cars"] <= used


def test_solver_proves_that_too_few_cars_cannot_work():
    p = problem(Test(0, "A", 20), Test(1, "B", 20))
    assert fits(p, 1).status == "impossible"
    assert fits(p, 2).status == "plan"
