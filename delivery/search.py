"""From-scratch full-state searches; heapq supplies only the priority queue.

Hafiz Muhammad Tayyab Zia (501652) | Mursaleen Ahmad (534907) | Eesha Siddiqui (501426)
"""
from collections import deque
from dataclasses import dataclass
import heapq
from itertools import count
from time import perf_counter
import tracemalloc
from .kernel import TransitionKernel


@dataclass
class Result:
    status: str
    route: list
    cost: float | None
    expanded: int
    runtime: float
    peak_bytes: int | None
    generated: int = 0
    duplicates: int = 0
    depth_reached: int = 0


@dataclass(slots=True)
class Node:
    state: object
    g: float
    parent: object = None


def search(problem, start=None, algorithm="astar", heuristic=None, depth=120,
           seconds=10, memory_bytes=64 * 1024 * 1024, measure_memory=True,
           max_expanded=None):
    """Soft traced-allocation cap checked per iteration, including preprocessing.

    Untraced calls are for correctness/profiling or work-matched timing replay;
    memory_bytes is enforced only when measure_memory=True. No global caches.
    """
    if algorithm not in {"bfs", "ucs", "dls", "ids", "greedy", "astar"}:
        raise ValueError("Unknown search algorithm")
    if depth < 0 or seconds <= 0 or memory_bytes <= 0:
        raise ValueError("Invalid resource limit")
    start = start or problem.initial_state()
    problem.validate_state(start)
    heuristic = heuristic or (lambda s: 0)
    began = perf_counter()
    if measure_memory:
        if tracemalloc.is_tracing():
            raise RuntimeError("Search requires ownership of tracemalloc")
        tracemalloc.start()
    expanded = generated = duplicates = depth_reached = 0
    status, route, solution = "exhausted", [], None

    class Limit(Exception):
        pass

    def check():
        if perf_counter() - began >= seconds:
            raise Limit("time_limit")
        if measure_memory and tracemalloc.get_traced_memory()[0] >= memory_bytes:
            raise Limit("memory_limit")
        if max_expanded is not None and expanded >= max_expanded:
            raise Limit("expansion_limit")

    try:
        kernel = TransitionKernel(problem)
        check()
        if algorithm in {"dls", "ids"}:
            for bound in (range(depth + 1) if algorithm == "ids" else [depth]):
                stack = [(start, 0., None)]
                active = set()
                cutoff = False
                while stack:
                    check()
                    s, g, iterator = stack[-1]
                    if iterator is None:
                        depth_reached = max(depth_reached, len(stack) - 1)
                        if len(s.delivered) == len(problem.city.stops):
                            route = [x[0].position for x in stack]
                            solution, status = g, "success"
                            break
                        if len(stack) - 1 == bound:
                            cutoff |= any(t not in active and t != s
                                          for t, _ in kernel.successors(s))
                            stack.pop()
                            continue
                        expanded += 1
                        active.add(s)
                        iterator = iter(kernel.successors(s))
                        stack[-1] = (s, g, iterator)
                    successor = next(iterator, None)
                    if successor is None:
                        active.remove(s)
                        stack.pop()
                    else:
                        t, cost = successor
                        generated += 1
                        if t not in active:
                            stack.append((t, g + cost, None))
                        else:
                            duplicates += 1
                if status == "success":
                    break
                status = "depth_cutoff" if cutoff else "exhausted"
                if not cutoff:
                    break
        else:
            serial = count()
            frontier = deque() if algorithm == "bfs" else []
            best = {start: 0.}

            def push(node):
                if algorithm == "bfs":
                    frontier.append(node)
                else:
                    h = heuristic(node.state) if algorithm != "ucs" else 0
                    priority = h if algorithm == "greedy" else node.g + h
                    heapq.heappush(frontier, (priority, next(serial), node))

            push(Node(start, 0.))
            while frontier:
                check()
                node = frontier.popleft() if algorithm == "bfs" else heapq.heappop(frontier)[2]
                s, g = node.state, node.g
                if g != best[s]:
                    continue
                if len(s.delivered) == len(problem.city.stops):
                    solution, status = g, "success"
                    while node is not None:
                        route.append(node.state.position)
                        node = node.parent
                    route.reverse()
                    depth_reached = len(route) - 1
                    break
                expanded += 1
                for t, cost in kernel.successors(s):
                    generated += 1
                    ng = g + cost
                    if t not in best or (algorithm != "bfs" and ng < best[t]):
                        best[t] = ng
                        push(Node(t, ng, node))
                    else:
                        duplicates += 1
    except Limit as error:
        status = str(error)
    finally:
        peak = tracemalloc.get_traced_memory()[1] if measure_memory else None
        if measure_memory:
            tracemalloc.stop()
    return Result(status, route, solution, expanded, perf_counter() - began, peak,
                  generated, duplicates, depth_reached)


class SearchIncomplete(RuntimeError):
    def __init__(self, result):
        self.result = result
        super().__init__(f"Search did not produce a route: {result.status}")


def planner_search(algorithm="astar", kind="custom", **limits):
    """Adapter returning routes; incomplete runs raise with the full measured result."""
    from .heuristics import make_heuristic

    def plan(problem, state):
        result = search(problem, state, algorithm, make_heuristic(problem, kind), **limits)
        if result.status != "success":
            raise SearchIncomplete(result)
        return result.route
    return plan
