"""Reference replay, deterministic sampling and small-map verification fixtures.

Hafiz Muhammad Tayyab Zia (501652) | Mursaleen Ahmad (534907) | Eesha Siddiqui (501426)
"""
from collections import deque, Counter
from dataclasses import replace
from random import Random
from statistics import median
import numpy as np
from .grid import City, cost_map_numpy
from .model import DeliveryProblem, Rules
from .kernel import TransitionKernel
from .heuristics import make_heuristic


def weighted_example():
    """Two-route fixture: rival is on an explicitly isolated test component."""
    grid = np.full((5, 5), -1, dtype=int)
    grid[:2, :4] = 0
    grid[0, 1:3] = 2
    grid[4, 4] = 0
    costs = cost_map_numpy(grid, dict(road=3, grass=4, mud=8, ford=9))
    city = City(grid, costs, (0, 0), ((0, 3),))
    return DeliveryProblem(city, Rules((((0, 1), 2), ((1, 1), 2)), 2, (4, 4)))


def replay(problem, route, expected_cost=None, start=None):
    state = start or problem.initial_state()
    if not route or tuple(route[0]) != state.position:
        raise AssertionError("Route does not start at the supplied state")
    total = 0.
    events = Counter()
    trace = []
    for position in route[1:]:
        t = problem.step(state, tuple(position))
        trace.append(dict(position=t.state.position, rival=t.state.rival_position,
                          delivered=sorted(t.state.delivered), stolen=sorted(t.state.stolen),
                          budget=t.state.budget, cost=t.travel_cost, toll=t.toll_paid,
                          events=t.events))
        total += t.travel_cost
        events.update(event.split(":")[0] for event in t.events)
        state = t.state
    if not problem.is_goal(state) or (expected_cost is not None and total != expected_cost):
        raise AssertionError("Route does not complete delivery at its reported cost")
    return dict(cost=total, steps=len(route)-1, delivered=sorted(state.delivered),
                remaining_budget=state.budget, events=dict(events), transitions=trace)


def check_transitions(problem, breadth_states=1500, walk_steps=6000, seed=501652):
    """Breadth prefix plus seeded walks, including explicit depot recovery paths in tests."""
    kernel = TransitionKernel(problem)
    heuristics = {k: make_heuristic(problem, k) for k in ("nearest", "farthest", "custom")}
    queue, seen = deque([problem.initial_state()]), {problem.initial_state()}
    violations = {k: 0 for k in heuristics}
    checked = mismatches = 0
    events = Counter()

    def inspect(s):
        nonlocal checked, mismatches
        fast = list(kernel.successors(s))
        reference = [problem.step(s, a) for a in problem.actions(s)]
        mismatches += fast != [(t.state, t.travel_cost) for t in reference]
        for t in reference:
            checked += 1
            events.update(e.split(":")[0] for e in t.events)
            for name, h in heuristics.items():
                violations[name] += h(s) > t.travel_cost + h(t.state) + 1e-9
        return reference

    visited = 0
    while queue and visited < breadth_states:
        s = queue.popleft()
        visited += 1
        if problem.is_goal(s):
            continue
        for t in inspect(s):
            if t.state not in seen:
                seen.add(t.state)
                queue.append(t.state)
    rng, s = Random(seed), problem.initial_state()
    for _ in range(walk_steps):
        options = [] if problem.is_goal(s) else inspect(s)
        s = rng.choice(options).state if options else problem.initial_state()
    return dict(seed=seed, breadth_states=visited, random_walk_steps=walk_steps,
                transitions=checked, kernel_mismatches=mismatches,
                consistency_violations=violations, observed_events=dict(events))


def exact_small_graph(problem):
    """Independent reference-state enumeration and Bellman fixed point, no heap search."""
    start = problem.initial_state()
    graph, queue, seen = {}, deque([start]), {start}
    while queue:
        s = queue.popleft()
        edges = [] if problem.is_goal(s) else [
            (t.state, t.travel_cost) for a in problem.actions(s)
            for t in [problem.step(s, a)]]
        graph[s] = edges
        for t, _ in edges:
            if t not in seen:
                seen.add(t)
                queue.append(t)
    values = {s: 0. if problem.is_goal(s) else float("inf") for s in graph}
    for _ in range(len(graph)):
        changed = False
        for s, edges in graph.items():
            candidate = min((c + values[t] for t, c in edges), default=values[s])
            if candidate < values[s]:
                values[s], changed = candidate, True
        if not changed:
            break
    return graph, values


def small_oracle_evidence():
    """Summarize the same solvable and infeasible families used by regression tests."""
    from .search import search
    cases = []
    for terrain in range(4):
        p = weighted_example()
        p.city.grid[0, 1] = terrain
        p.city.costs[0, 1] = (3, 4, 8, 9)[terrain]
        cases.append((f"solvable-terrain-{terrain}", p))
    p = weighted_example()
    cases.append(("solvable-two-stops", DeliveryProblem(
        replace(p.city, stops=((0, 3), (1, 3))), p.rules)))
    for terrain in range(3):
        grid = np.zeros((3, 3), dtype=int)
        grid[1, 1] = terrain
        city = City(grid, cost_map_numpy(grid, dict(road=3, grass=4, mud=8, ford=9)),
                    (0, 0), ((0, 2), (2, 0)))
        cases.append((f"infeasible-connected-rival-{terrain}",
                      DeliveryProblem(city, Rules((((0, 1), 2),), 2, (2, 2)))))
    evidence = []
    for label, problem in cases:
        graph, values = exact_small_graph(problem)
        optimum = values[problem.initial_state()]
        bounds, consistency = {}, {}
        for name in ("nearest", "farthest", "custom"):
            h = make_heuristic(problem, name)
            bounds[name] = sum(h(s) > values[s] for s in graph)
            consistency[name] = sum(h(s) > c+h(t) for s, edges in graph.items() for t, c in edges)
        results = []
        for algorithm in ("ucs", "astar"):
            r = search(problem, algorithm=algorithm, heuristic=make_heuristic(problem),
                       measure_memory=False)
            expected_status = "exhausted" if optimum == float("inf") else "success"
            if r.status != expected_status or (r.status == "success" and r.cost != optimum):
                raise AssertionError("Search disagrees with independent small-graph oracle")
            if r.status == "success":
                replay(problem, r.route, r.cost)
            results.append(dict(algorithm=algorithm, status=r.status, cost=r.cost,
                                expanded=r.expanded, runtime=r.runtime))
        if any(bounds.values()) or any(consistency.values()):
            raise AssertionError("Invalid admissible heuristic")
        evidence.append(dict(case=label, states=len(graph), edges=sum(map(len, graph.values())),
                             optimal_cost=None if optimum == float("inf") else optimum,
                             feasible=optimum != float("inf"), admissibility_violations=bounds,
                             consistency_violations=consistency, results=results))
    return evidence


def counterexample_timing(repetitions=100):
    """Independent timing repeats; no correctness decision depends on wall time."""
    from .search import search
    p = weighted_example()
    timings = {"ucs/custom": [], "astar/custom": [], "astar/weighted": []}
    for _ in range(repetitions):
        for label in timings:
            algorithm, kind = label.split("/")
            r = search(p, algorithm=algorithm, heuristic=make_heuristic(p, kind),
                       measure_memory=False)
            timings[label].append(r.runtime)
    return dict(repetitions=repetitions,
                median_untraced_seconds={k: median(v) for k, v in timings.items()})
