"""Standalone original-stop games with external slip draws and full-state replanning.

Hafiz Muhammad Tayyab Zia (501652) | Mursaleen Ahmad (534907) | Eesha Siddiqui (501426)
"""
from dataclasses import replace
from math import sqrt
from delivery.identity import STAMP
from delivery.planning import PlanningService
from delivery.search import SearchIncomplete, planner_search
from control_tower.parcels import RandomStream, random_stream
from .evaluation import InitialEvaluation, Weights
from .game import GameState, GameStatus, HalfTurn, OELGame, Player
from .rules import WAIT, Action, SearchGame
from .search import alpha_beta, minimax


def _snapshot(state):
    return dict(position=state.position, delivered=sorted(state.delivered), stolen=sorted(state.stolen),
                budget=state.budget, rival_position=state.rival_position)


def wilson(successes: int, total: int) -> tuple[float, float]:
    """Marginal two-sided Wilson 95% interval for a binary proportion."""
    if type(total) is not int or type(successes) is not int or not 0 <= successes <= total or total == 0:
        raise ValueError('Wilson requires integer counts and a positive denominator')
    z = 1.959963984540054
    p = successes / total
    denominator = 1 + z*z/total
    center = (p + z*z/(2*total)) / denominator
    half = z * sqrt(p*(1-p)/total + z*z/(4*total*total)) / denominator
    return max(0.0, center-half), min(1.0, center+half)


def attempt(space: SearchGame, state: GameState, action: Action, *, slipped: bool,
            side: int = 0) -> tuple[HalfTurn, bool, float]:
    """Actual move uses left/right deviation, never a future game-tree draw.

    Invalid deviation: stay, no terrain route cost or toll, no delivery/reload;
    consume the attempt/ply and record attempted-edge time as wasted units.
    """
    if action not in space.legal_actions(state):
        raise ValueError('Commanded action must be legal')
    if action == WAIT or not slipped:
        return space.apply(state, action), False, 0.0
    if type(side) is not int or side not in (0, 1):
        raise ValueError('Slip side must be 0 (left) or 1 (right)')
    row, col = state.oel_state.position
    dr, dc = action[0]-row, action[1]-col
    delta = (-dc, dr) if side == 0 else (dc, -dr)
    destination = row+delta[0], col+delta[1]
    if destination in space.game.vehicle_actions(state):
        return space.game.vehicle_half_turn(state, destination), True, 0.0
    wasted = space.game.problem.cost(state.oel_state.position, action)
    pending = replace(state, to_move=Player.MIN, plies=state.plies+1, vehicle_moves=state.vehicle_moves+1)
    return HalfTurn(pending, 0.0, 0, ('slip:blocked',)), True, wasted


def play_game(problem, *, algorithm: str, seed_index: int, base_seed: int,
              weights: Weights = Weights(), depth: int = 4, max_attempts: int = 200,
              slip_probability: float = .22, opponent: str = 'alpha_beta') -> dict:
    if algorithm not in ('minimax', 'alpha_beta') or opponent not in ('greedy', 'alpha_beta'):
        raise ValueError('Unknown controller/opponent')
    if type(max_attempts) is not int or max_attempts < 1:
        raise ValueError('A positive experimental attempt bound is required')
    if not 0 <= slip_probability <= 1:
        raise ValueError('Invalid slip probability')
    if type(depth) is not int or depth < 1:
        raise ValueError('A positive search depth is required')
    game = OELGame(problem)
    space = SearchGame(game)
    state = game.from_oel()
    controller = minimax if algorithm == 'minimax' else alpha_beta
    # Deterministic expansion cap for nominal route advice, NOT adversarial search.
    # Incomplete advice is recorded; never used as an executable/certified route.
    planner = PlanningService(problem, planner_search(seconds=60, max_expanded=2000, measure_memory=False))
    rival_evaluation = InitialEvaluation(game, Weights())
    plan_statuses = []
    guide = ()

    def replan(live):
        try:
            route = planner.search(problem, live.oel_state)  # Original full State, no fresh episode.
            plan_statuses.append('success')
            return tuple(route)
        except SearchIncomplete as error:
            plan_statuses.append(error.result.status)
            return ()

    guide = replan(state)
    trace = []
    stats = dict(visited_nodes=0, expanded_nodes=0, evaluated_leaves=0, cutoffs=0)
    runtime = 0.0
    slips = waits = 0
    wasted = 0.0
    for index in range(max_attempts):
        if game.status(state).terminal:
            break
        decision = controller(space, state, depth, evaluate=InitialEvaluation(game, weights, guide))
        for key in stats:
            stats[key] += getattr(decision.stats, key)
        runtime += decision.runtime_seconds
        if decision.action is None:
            raise RuntimeError('Nonterminal controller returned no action')
        rng = random_stream(seed_index, RandomStream.SLIPS, base_seed=base_seed,
                            vehicle_index=0, attempt_index=index)
        # Consume a fixed pair per attempt; WAIT does not itself slip.
        trigger, side_draw = rng.random(2)
        first, slipped, lost = attempt(space, state, decision.action,
            slipped=decision.action != WAIT and trigger < slip_probability, side=int(side_draw >= .5))
        slips += slipped
        waits += decision.action == WAIT
        wasted += lost
        state = first.state
        reply = None
        events = first.events
        if game.status(state) != GameStatus.COMPLETE:
            reply = (game.inherited_greedy_reply(state) if opponent == 'greedy' else
                     alpha_beta(space, state, 4, evaluate=rival_evaluation).action)
            if reply is None:
                raise RuntimeError('Pending rival turn returned no action')
            second = game.rival_half_turn(state, reply)
            state = second.state
            events += second.events
        planning = None
        if slipped and not game.status(state).terminal:
            guide = replan(state)
            planning = plan_statuses[-1]
        elif guide and state.oel_state.position in guide:
            guide = guide[guide.index(state.oel_state.position):]
        trace.append(dict(attempt=index, action=decision.action, rival_reply=reply,
            slipped=slipped, wasted_units=lost, replanning=planning,
            state=_snapshot(state.oel_state), events=events))
    status = game.status(state)
    outcome = ('win' if status == GameStatus.COMPLETE else 'loss' if status == GameStatus.IMMOBILE
               else 'draw_cutoff')
    return dict(group_stamp=STAMP, algorithm=algorithm, seed_index=seed_index, base_seed=base_seed,
        depth=depth, opponent=opponent, opponent_depth=4, max_attempts=max_attempts,
        outcome=outcome, attempts=state.vehicle_moves, travel_cost=state.travel_cost,
        delivered=len(state.oel_state.delivered), slip_events=slips, waits=waits,
        wasted_units=wasted, replans_after_slips=sum(t['replanning'] is not None for t in trace),
        planning_statuses=plan_statuses, search_stats=stats, search_runtime_seconds=runtime,
        final_state=_snapshot(state.oel_state), trace=trace)
