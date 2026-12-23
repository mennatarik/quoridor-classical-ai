"""Layout geometry, button widgets, and mouse/keyboard input mapping."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import pygame


@dataclass(frozen=True)
class UIAction:
    kind: str
    payload: Any = None


@dataclass
class Button:
    rect: pygame.Rect
    label: str
    action: UIAction
    active: bool = False
    enabled: bool = True
    variant: str = "secondary"

    def contains(self, pos: tuple[int, int]) -> bool:
        return self.enabled and self.rect.collidepoint(pos)


@dataclass
class UIState:
    tool: str = "move"  # "move" or "wall"
    wall_orientation: str = "h"  # "h" or "v"
    hover_move: Any = None
    hover_valid: bool = False
    hover_reason: str = ""
    status_text: str = "Click a highlighted cell to move, or hover a groove to place a wall."
    status_tone: str = "info"  # "info", "ok", "error", "warn"
    ai_thinking: bool = False
    last_ai_stats: str = ""

    def set_status(self, text: str, tone: str = "info") -> None:
        self.status_text = text
        self.status_tone = tone


@dataclass(frozen=True)
class BoardLayout:
    board_size: int
    board_rect: pygame.Rect
    grid_rect: pygame.Rect
    origin_x: int
    origin_y: int
    cell: int
    gap: int
    step: int

    @classmethod
    def compute(
        cls,
        board_size: int,
        board_left: int = 44,
        board_top: int = 48,
        board_area: int = 664,
        padding: int = 18,
    ) -> BoardLayout:
        inner = board_area - 2 * padding
        gap = max(8, round(inner / (board_size * 5.2)))
        cell = (inner - (board_size - 1) * gap) // board_size
        total_grid = board_size * cell + (board_size - 1) * gap
        origin_x = board_left + (board_area - total_grid) // 2
        origin_y = board_top + (board_area - total_grid) // 2
        return cls(
            board_size=board_size,
            board_rect=pygame.Rect(board_left, board_top, board_area, board_area),
            grid_rect=pygame.Rect(origin_x, origin_y, total_grid, total_grid),
            origin_x=origin_x,
            origin_y=origin_y,
            cell=cell,
            gap=gap,
            step=cell + gap,
        )

    def cell_rect(self, row: int, col: int) -> pygame.Rect:
        return pygame.Rect(
            self.origin_x + col * self.step,
            self.origin_y + row * self.step,
            self.cell,
            self.cell,
        )

    def cell_center(self, row: int, col: int) -> tuple[int, int]:
        rect = self.cell_rect(row, col)
        return rect.centerx, rect.centery

    def wall_rect(self, orientation: str, row: int, col: int) -> pygame.Rect:
        if orientation == "h":
            return pygame.Rect(
                self.origin_x + col * self.step,
                self.origin_y + row * self.step + self.cell,
                2 * self.cell + self.gap,
                self.gap,
            )
        return pygame.Rect(
            self.origin_x + col * self.step + self.cell,
            self.origin_y + row * self.step,
            self.gap,
            2 * self.cell + self.gap,
        )

    def pixel_to_cell(self, mx: int, my: int) -> tuple[int, int] | None:
        if not self.grid_rect.collidepoint(mx, my):
            return None
        rx = mx - self.origin_x
        ry = my - self.origin_y
        col = rx // self.step
        row = ry // self.step
        ox = rx % self.step
        oy = ry % self.step
        if (
            0 <= row < self.board_size
            and 0 <= col < self.board_size
            and ox < self.cell
            and oy < self.cell
        ):
            return int(row), int(col)
        return None

    def pixel_to_wall_anchor(self, mx: int, my: int) -> tuple[int, int] | None:
        if not self.grid_rect.collidepoint(mx, my):
            return None
        limit = self.board_size - 1
        offset = self.cell + self.gap / 2.0
        col = int(round((mx - self.origin_x - offset) / self.step))
        row = int(round((my - self.origin_y - offset) / self.step))
        row = max(0, min(limit - 1, row))
        col = max(0, min(limit - 1, col))
        return row, col

    def pixel_to_move(
        self,
        mx: int,
        my: int,
        tool: str,
        wall_orientation: str,
    ) -> Any:
        if not self.grid_rect.collidepoint(mx, my):
            return None

        if tool == "wall":
            anchor = self.pixel_to_wall_anchor(mx, my)
            return ("wall", wall_orientation, anchor) if anchor is not None else None

        cell_pos = self.pixel_to_cell(mx, my)
        if cell_pos is not None:
            return ("move", cell_pos)

        ox = (mx - self.origin_x) % self.step
        oy = (my - self.origin_y) % self.step
        in_v_gap = ox >= self.cell
        in_h_gap = oy >= self.cell
        if in_h_gap and not in_v_gap:
            orientation = "h"
        elif in_v_gap and not in_h_gap:
            orientation = "v"
        else:
            orientation = wall_orientation
        anchor = self.pixel_to_wall_anchor(mx, my)
        return ("wall", orientation, anchor) if anchor is not None else None


def handle_game_event(
    event: pygame.event.Event,
    layout: BoardLayout,
    buttons: list[Button],
    ui_state: UIState,
    *,
    game_over: bool = False,
) -> UIAction | None:
    if event.type == pygame.QUIT:
        return UIAction("quit")

    if event.type == pygame.KEYDOWN:
        ctrl = bool(event.mod & (pygame.KMOD_CTRL | pygame.KMOD_META))
        shift = bool(event.mod & pygame.KMOD_SHIFT)
        if ctrl and event.key == pygame.K_z:
            return UIAction("redo" if shift else "undo")
        if ctrl and event.key == pygame.K_y:
            return UIAction("redo")
        if event.key == pygame.K_r:
            return UIAction("reset")
        if event.key == pygame.K_ESCAPE:
            return UIAction("menu")
        if event.key == pygame.K_TAB:
            return UIAction("toggle_orientation")
        if event.key == pygame.K_h:
            return UIAction("set_tool", ("wall", "h"))
        if event.key == pygame.K_v:
            return UIAction("set_tool", ("wall", "v"))
        if event.key == pygame.K_m:
            return UIAction("set_tool", ("move", ui_state.wall_orientation))
        return None

    if event.type == pygame.MOUSEBUTTONDOWN:
        if event.button == 3 and not game_over and layout.grid_rect.collidepoint(event.pos):
            return UIAction("toggle_orientation")
        if event.button != 1:
            return None

        for button in buttons:
            if button.contains(event.pos):
                return button.action

        if game_over:
            return None

        move = layout.pixel_to_move(
            event.pos[0],
            event.pos[1],
            ui_state.tool,
            ui_state.wall_orientation,
        )
        if move is not None:
            return UIAction("attempt_move", move)

    return None