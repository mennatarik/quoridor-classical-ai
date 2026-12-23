"""Entry point: wires the Pygame UI, engine rules/history, and AI agents."""

from __future__ import annotations

import random
import sys
from dataclasses import replace
from typing import Any

import pygame

from ai.baselines import choose_greedy_move, choose_random_move
from ai.evaluator import evaluate, shortest_path_length
from ai.search import SearchResult, choose_hard_move, minimax_fixed_depth
from engine.history import HistoryManager
from engine.pathfinder import path_exists
from engine.rules import PawnMove, WallMove, legal_actions
from engine.state import MAX_WALLS_PER_PLAYER, MIN_WALLS_PER_PLAYER, GameState
from ui.controls import BoardLayout, UIState, handle_game_event
from ui.renderer import WINDOW_HEIGHT, WINDOW_WIDTH, GameRenderer
from ui.screens import (
    GameConfig,
    MenuScreen,
    ai_display_name,
    build_game_over_buttons,
    draw_game_over_overlay,
)

Move = Any


def to_engine_action(state: GameState, move: Move) -> PawnMove | WallMove:
    """Convert UI tuples or adapter outputs into engine PawnMove / WallMove objects."""
    if isinstance(move, (PawnMove, WallMove)):
        return move
    if isinstance(move, tuple) and move:
        if move[0] == "move":
            dst = (int(move[1][0]), int(move[1][1]))
            return PawnMove(state.current_player, state.pawns[state.current_player], dst)
        if move[0] == "wall":
            ori = str(move[1]).upper()
            row, col = int(move[2][0]), int(move[2][1])
            return WallMove(state.current_player, ori, row, col)
    raise ValueError(f"Unsupported move format: {move!r}")


def validate_wall_placement(
    state: GameState,
    orientation: str,
    anchor: tuple[int, int],
) -> tuple[bool, str]:
    """Validate wall placement and return a user-friendly rejection reason."""
    player = state.current_player
    if state.winner is not None:
        return False, "Match is already finished."
    if state.walls_left[player] <= 0:
        return False, "No walls remaining."

    ori = orientation.upper()
    row, col = anchor
    limit = state.board_size - 1
    if ori not in ("H", "V"):
        return False, "Invalid wall orientation."
    if not (0 <= row < limit and 0 <= col < limit):
        return False, "Wall anchor is outside the board."

    if ori == "H":
        if (row, col) in state.horizontal_walls:
            return False, "A horizontal wall is already here."
        if (row, col - 1) in state.horizontal_walls or (row, col + 1) in state.horizontal_walls:
            return False, "Cannot overlap an adjacent horizontal wall."
        if (row, col) in state.vertical_walls:
            return False, "Cannot cross a vertical wall."
        candidate = replace(state, horizontal_walls=state.horizontal_walls | {(row, col)})
    else:
        if (row, col) in state.vertical_walls:
            return False, "A vertical wall is already here."
        if (row - 1, col) in state.vertical_walls or (row + 1, col) in state.vertical_walls:
            return False, "Cannot overlap an adjacent vertical wall."
        if (row, col) in state.horizontal_walls:
            return False, "Cannot cross a horizontal wall."
        candidate = replace(state, vertical_walls=state.vertical_walls | {(row, col)})

    if not path_exists(candidate, 0) or not path_exists(candidate, 1):
        return False, "Blocked! Both players must keep a path to their goal."
    return True, ""


def validate_move(
    state: GameState,
    move: Move,
    legal_targets: set[tuple[int, int]],
) -> tuple[bool, str]:
    if move[0] == "move":
        if move[1] in legal_targets:
            return True, ""
        return False, "Select a highlighted legal cell."
    _, ori, anchor = move
    return validate_wall_placement(state, ori, anchor)


def undo_plies_needed(state: GameState, config: GameConfig) -> int:
    if config.mode == "pvp":
        return 1
    if state.winner == config.human_player:
        return 1
    return 2


def redo_plies_needed(redo_count: int, config: GameConfig) -> int:
    if config.mode == "pvp" or redo_count == 1:
        return 1
    return 2


def player_labels_for(config: GameConfig) -> tuple[str, str]:
    if config.mode == "pvp":
        return "Player 0", "Player 1"
    ai_tag = f"AI ({config.ai_level.title()})"
    if config.human_player == 0:
        return "You (P0)", ai_tag
    return ai_tag, "You (P1)"


def format_action(action: PawnMove | WallMove) -> str:
    if isinstance(action, PawnMove):
        r, c = action.dst
        return f"moved to ({r}, {c})"
    label = "horizontal" if action.orientation == "H" else "vertical"
    return f"placed {label} wall at ({action.row}, {action.col})"


def choose_ai_move(
    state: GameState,
    config: GameConfig,
    rng: random.Random,
) -> tuple[PawnMove | WallMove, SearchResult | None]:
    if config.ai_level == "random":
        move = choose_random_move(state, rng)
        return to_engine_action(state, move), None
    if config.ai_level == "greedy":
        move = choose_greedy_move(state, rng)
        return to_engine_action(state, move), None
    if config.ai_level == "medium":
        result = minimax_fixed_depth(state, depth=3, evaluate_fn=evaluate)
        return to_engine_action(state, result.move), result
    result = choose_hard_move(state, time_limit=2.0, evaluate_fn=evaluate)
    return to_engine_action(state, result.move), result


def main() -> None:
    pygame.init()
    screen = pygame.display.set_mode((WINDOW_WIDTH, WINDOW_HEIGHT))
    pygame.display.set_caption("Quoridor - CSE472s Classical AI")
    clock = pygame.time.Clock()

    rng = random.Random()
    menu = MenuScreen()
    renderer = GameRenderer()
    config = GameConfig()
    history = HistoryManager()
    ui_state = UIState()

    screen_mode = "menu"
    state = GameState(board_size=config.board_size, walls_per_player=config.walls_per_player)
    layout = BoardLayout.compute(config.board_size)
    undo_count = 0
    redo_count = 0

    cached_targets_state: GameState | None = None
    cached_targets: set[tuple[int, int]] = set()
    cached_distances_state: GameState | None = None
    cached_distances: tuple[int, int] = (0, 0)
    cached_hover_key: tuple[GameState, Move] | None = None
    cached_hover_valid = False
    cached_hover_reason = ""

    def reset_caches() -> None:
        nonlocal cached_targets_state, cached_targets
        nonlocal cached_distances_state, cached_distances
        nonlocal cached_hover_key, cached_hover_valid, cached_hover_reason
        cached_targets_state = None
        cached_targets = set()
        cached_distances_state = None
        cached_distances = (0, 0)
        cached_hover_key = None
        cached_hover_valid = False
        cached_hover_reason = ""

    def start_fresh_match() -> None:
        nonlocal state, layout, undo_count, redo_count
        history.clear()
        undo_count = 0
        redo_count = 0
        reset_caches()
        state = GameState(
            board_size=config.board_size,
            walls_per_player=config.walls_per_player,
        )
        layout = BoardLayout.compute(config.board_size)
        ui_state.tool = "move"
        ui_state.wall_orientation = "h"
        ui_state.hover_move = None
        ui_state.hover_valid = False
        ui_state.hover_reason = ""
        ui_state.ai_thinking = False
        ui_state.last_ai_stats = ""
        ui_state.set_status("Match started. Move your pawn or hover a groove to place a wall.", "ok")

    running = True
    while running:
        mouse_pos = pygame.mouse.get_pos()

        if screen_mode == "menu":
            for event in pygame.event.get():
                action = menu.handle_event(event, config)
                if action is None:
                    continue
                if action.kind == "quit":
                    running = False
                elif action.kind == "set_mode":
                    config.mode = action.payload
                elif action.kind == "set_ai":
                    config.ai_level = action.payload
                elif action.kind == "set_side":
                    config.human_player = action.payload
                elif action.kind == "set_size":
                    config.board_size = action.payload
                elif action.kind == "adjust_walls":
                    config.walls_per_player = max(
                        MIN_WALLS_PER_PLAYER,
                        min(MAX_WALLS_PER_PLAYER, config.walls_per_player + action.payload),
                    )
                elif action.kind == "start":
                    start_fresh_match()
                    screen_mode = "game"

            menu.draw(screen, config, mouse_pos)
            pygame.display.flip()
            clock.tick(60)
            continue

        is_human_turn = (
            state.winner is None
            and (config.mode == "pvp" or state.current_player == config.human_player)
        )
        labels = player_labels_for(config)
        subtitle = (
            f"{config.board_size}x{config.board_size}  |  PvP  |  Walls: {config.walls_per_player}"
            if config.mode == "pvp"
            else f"{config.board_size}x{config.board_size}  |  {ai_display_name(config.ai_level)}"
        )

        if is_human_turn:
            if cached_targets_state != state:
                cached_targets = {
                    act.dst for act in legal_actions(state) if isinstance(act, PawnMove)
                }
                cached_targets_state = state
            legal_targets = cached_targets
        else:
            legal_targets = set()

        undo_plies = undo_plies_needed(state, config)
        redo_plies = redo_plies_needed(redo_count, config)
        can_undo = undo_count >= undo_plies
        can_redo = redo_count >= redo_plies

        hud_buttons = renderer.build_hud_buttons(
            ui_state,
            can_undo=can_undo,
            can_redo=can_redo,
            game_over=state.winner is not None,
        )
        overlay_buttons = build_game_over_buttons() if state.winner is not None else []
        all_buttons = hud_buttons + overlay_buttons

        if is_human_turn and not ui_state.ai_thinking:
            hover = layout.pixel_to_move(
                mouse_pos[0],
                mouse_pos[1],
                ui_state.tool,
                ui_state.wall_orientation,
            )
            ui_state.hover_move = hover
            if hover is not None:
                hover_key = (state, hover)
                if hover_key != cached_hover_key:
                    cached_hover_valid, cached_hover_reason = validate_move(
                        state, hover, legal_targets
                    )
                    cached_hover_key = hover_key
                ui_state.hover_valid = cached_hover_valid
                ui_state.hover_reason = cached_hover_reason
            else:
                ui_state.hover_valid = False
                ui_state.hover_reason = ""
        else:
            ui_state.hover_move = None
            ui_state.hover_valid = False
            ui_state.hover_reason = ""

        for event in pygame.event.get():
            action = handle_game_event(
                event,
                layout,
                all_buttons,
                ui_state,
                game_over=state.winner is not None,
            )
            if action is None:
                continue

            if action.kind == "quit":
                running = False
                break
            if action.kind == "menu":
                history.clear()
                undo_count = 0
                redo_count = 0
                reset_caches()
                screen_mode = "menu"
                break
            if action.kind == "reset":
                start_fresh_match()
                break
            if action.kind == "toggle_orientation":
                ui_state.wall_orientation = "v" if ui_state.wall_orientation == "h" else "h"
                ui_state.tool = "wall"
                ui_state.set_status(
                    f"Wall mode: {'Horizontal' if ui_state.wall_orientation == 'h' else 'Vertical'}.",
                    "info",
                )
                continue
            if action.kind == "set_tool":
                ui_state.tool, ui_state.wall_orientation = action.payload
                if ui_state.tool == "move":
                    ui_state.set_status("Move mode active.", "info")
                else:
                    label = "Horizontal" if ui_state.wall_orientation == "h" else "Vertical"
                    ui_state.set_status(
                        f"Wall mode: {label}. Press Tab or Right-Click to rotate.",
                        "info",
                    )
                continue
            if action.kind == "undo":
                if not can_undo:
                    ui_state.set_status("Nothing left to undo.", "warn")
                    continue
                state = history.undo(state, plies=undo_plies)
                undo_count -= undo_plies
                redo_count += undo_plies
                unit = "ply" if undo_plies == 1 else "plies"
                ui_state.set_status(f"Undid {undo_plies} {unit}.", "info")
                break
            if action.kind == "redo":
                if not can_redo:
                    ui_state.set_status("Nothing to redo.", "warn")
                    continue
                state = history.redo(state, plies=redo_plies)
                undo_count += redo_plies
                redo_count -= redo_plies
                unit = "ply" if redo_plies == 1 else "plies"
                ui_state.set_status(f"Redid {redo_plies} {unit}.", "info")
                break
            if action.kind == "attempt_move" and is_human_turn:
                move = action.payload
                ok, reason = validate_move(state, move, legal_targets)
                if not ok:
                    ui_state.set_status(reason, "error")
                    continue
                engine_action = to_engine_action(state, move)
                mover_name = labels[state.current_player]
                try:
                    new_state = history.do(state, engine_action)
                except (ValueError, TypeError) as exc:
                    ui_state.set_status(str(exc), "error")
                    continue
                state = new_state
                undo_count += 1
                redo_count = 0
                if state.winner is not None:
                    ui_state.set_status(f"{labels[state.winner]} reached the goal row!", "ok")
                else:
                    ui_state.set_status(f"{mover_name} {format_action(engine_action)}.", "ok")
                break

        if not running or screen_mode != "game":
            continue

        is_human_turn = (
            state.winner is None
            and (config.mode == "pvp" or state.current_player == config.human_player)
        )
        if is_human_turn:
            if cached_targets_state != state:
                cached_targets = {
                    act.dst for act in legal_actions(state) if isinstance(act, PawnMove)
                }
                cached_targets_state = state
            legal_targets = cached_targets
        else:
            legal_targets = set()

        if cached_distances_state != state:
            cached_distances = (
                shortest_path_length(state, 0),
                shortest_path_length(state, 1),
            )
            cached_distances_state = state

        hud_buttons = renderer.build_hud_buttons(
            ui_state,
            can_undo=undo_count >= undo_plies_needed(state, config),
            can_redo=redo_count >= redo_plies_needed(redo_count, config),
            game_over=state.winner is not None,
        )

        ai_should_move = (
            config.mode == "pve"
            and state.winner is None
            and state.current_player != config.human_player
        )
        if ai_should_move:
            ui_state.ai_thinking = True
            ui_state.set_status(f"{labels[state.current_player]} is thinking...", "warn")

        renderer.draw(
            screen,
            state,
            layout,
            ui_state,
            hud_buttons,
            legal_pawn_targets=legal_targets,
            player_labels=labels,
            subtitle=subtitle,
            distances=cached_distances,
            mouse_pos=mouse_pos,
            show_human_hints=is_human_turn,
        )
        if state.winner is not None:
            draw_game_over_overlay(
                screen,
                winner_label=labels[state.winner],
                winner_player=state.winner,
                plies=undo_count,
                buttons=build_game_over_buttons(),
                mouse_pos=mouse_pos,
            )

        pygame.display.flip()

        if ai_should_move:
            pygame.event.pump()
            ai_name = labels[state.current_player]
            ai_action, search_res = choose_ai_move(state, config, rng)
            state = history.do(state, ai_action)
            undo_count += 1
            redo_count = 0
            ui_state.ai_thinking = False
            if search_res is not None:
                flag = " (timeout)" if search_res.timed_out else ""
                ui_state.last_ai_stats = (
                    f"Depth {search_res.depth_completed}  |  "
                    f"Nodes {search_res.nodes_searched}  |  "
                    f"{search_res.elapsed_seconds:.2f}s{flag}"
                )
            else:
                ui_state.last_ai_stats = f"{ai_display_name(config.ai_level)} (no search tree)"
            if state.winner is not None:
                ui_state.set_status(f"{ai_name} reached the goal row!", "warn")
            else:
                ui_state.set_status(f"{ai_name} {format_action(ai_action)}.", "info")
            pygame.event.clear([pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP])

        clock.tick(60)

    pygame.quit()


if __name__ == "__main__":
    sys.exit(main())