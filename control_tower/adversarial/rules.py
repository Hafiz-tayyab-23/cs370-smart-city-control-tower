"""Task 1 WAIT extension; the OEL-compatible adapter remains unchanged.

Hafiz Muhammad Tayyab Zia (501652) | Mursaleen Ahmad (534907) | Eesha Siddiqui (501426)
"""
from dataclasses import replace
from enum import Enum
from typing import TypeAlias
from delivery.grid import Cell
from .game import GameState, GameStatus, HalfTurn, OELGame, Player


class WaitAction(str, Enum):
    WAIT = 'WAIT'


WAIT = WaitAction.WAIT
Action: TypeAlias = Cell | WaitAction


class SearchGame:
    def __init__(self, game: OELGame):
        self.game = game

    def is_terminal(self, state: GameState) -> bool:
        return self.game.status(state).terminal

    def legal_actions(self, state: GameState) -> tuple[Action, ...]:
        actions = self.game.legal_actions(state)
        if not actions and self.game.status(state) == GameStatus.RIVAL_BLOCKED:
            return (WAIT,)
        return actions

    def apply(self, state: GameState, action: Action) -> HalfTurn:
        if action == WAIT:
            if self.legal_actions(state) != (WAIT,):
                raise ValueError('WAIT requires temporary rival blockage on a MAX turn')
            return HalfTurn(replace(state, to_move=Player.MIN, plies=state.plies + 1,
                                    vehicle_moves=state.vehicle_moves + 1), 0.0, 0, ('vehicle:wait',))
        return (self.game.vehicle_half_turn(state, action) if state.to_move == Player.MAX
                else self.game.rival_half_turn(state, action))

    def successor(self, state: GameState, action: Action) -> GameState:
        return self.apply(state, action).state
