"""Pygame rendering layer for board, pawns, walls, highlights, and HUD."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import pygame

from engine.state import GameState

from .controls import BoardLayout, Button, UIAction, UIState

WINDOW_WIDTH = 1120
WINDOW_HEIGHT = 760

PALETTE = {
    "bg": (248, 244, 246),
    "card": (255, 255, 255),
    "card_border": (227, 215, 220),
    "board_frame": (241, 232, 236),
    "cell": (253, 251, 252),
    "cell_border": (230, 220, 224),
    "goal_p0": (251, 234, 240),
    "goal_p1": (235, 241, 248),
    "groove": (236, 227, 231),
    "text": (52, 42, 50),
    "muted": (122, 108, 118),
    "p0": (217, 92, 135),
    "p0_dark": (163, 55, 94),
    "p0_soft": (249, 226, 235),
    "p1": (74, 111, 165),
    "p1_dark": (45, 75, 119),
    "p1_soft": (226, 236, 248),
    "wall": (62, 53, 64),
    "wall_highlight": (106, 94, 109),
    "ghost_ok": (56, 161, 105, 165),
    "ghost_bad": (214, 69, 80, 175),
    "btn_primary": (217, 92, 135),
    "btn_primary_hover": (198, 72, 116),
    "btn_secondary": (246, 240, 243),
    "btn_secondary_hover": (236, 225, 230),
    "btn_disabled": (244, 241, 242),
    "btn_disabled_text": (175, 166, 172),
    "info_bg": (243, 238, 241),
    "info_text": (84, 70, 80),
    "ok_bg": (229, 247, 237),
    "ok_text": (32, 112, 68),
    "error_bg": (253, 232, 234),
    "error_text": (168, 42, 52),
    "warn_bg": (254, 245, 224),
    "warn_text": (146, 98, 18),
}


def load_font(size: int, bold: bool = False) -> pygame.font.Font:
    return pygame.font.SysFont("segoeui,arial,dejavusans", size, bold=bold)


def draw_button(
    surface: pygame.Surface,
    button: Button,
    font: pygame.font.Font,
    mouse_pos: tuple[int, int],
) -> None:
    hovered = button.enabled and button.rect.collidepoint(mouse_pos)
    if not button.enabled:
        bg = PALETTE["btn_disabled"]
        fg = PALETTE["btn_disabled_text"]
        border = PALETTE["card_border"]
    elif button.active or button.variant == "primary":
        bg = PALETTE["btn_primary_hover"] if hovered else PALETTE["btn_primary"]
        fg = (255, 255, 255)
        border = bg
    else:
        bg = PALETTE["btn_secondary_hover"] if hovered else PALETTE["btn_secondary"]
        fg = PALETTE["text"]
        border = PALETTE["card_border"]

    pygame.draw.rect(surface, bg, button.rect, border_radius=10)
    pygame.draw.rect(surface, border, button.rect, width=1, border_radius=10)
    label_surf = font.render(button.label, True, fg)
    surface.blit(label_surf, label_surf.get_rect(center=button.rect.center))


def _wrap_text(text: str, font: pygame.font.Font, max_width: int) -> list[str]:
    words = text.split()
    if not words:
        return []
    lines: list[str] = []
    current = words[0]
    for word in words[1:]:
        trial = f"{current} {word}"
        if font.size(trial)[0] <= max_width:
            current = trial
        else:
            lines.append(current)
            current = word
    lines.append(current)
    return lines


class GameRenderer:
    def __init__(self) -> None:
        self.font_title = load_font(26, bold=True)
        self.font_heading = load_font(18, bold=True)
        self.font_body = load_font(15, bold=False)
        self.font_btn = load_font(14, bold=True)
        self.font_small = load_font(13, bold=False)
        self.hud_x = 736
        self.hud_w = 340
        self.hud_rect = pygame.Rect(self.hud_x, 48, self.hud_w, 664)

    def build_hud_buttons(
        self,
        ui_state: UIState,
        *,
        can_undo: bool,
        can_redo: bool,
        game_over: bool,
    ) -> list[Button]:
        inner_x = self.hud_x + 18
        inner_w = self.hud_w - 36
        gap = 8

        tool_w = (inner_w - 2 * gap) // 3
        tool_y = 408
        tool_h = 38
        buttons = [
            Button(
                pygame.Rect(inner_x, tool_y, tool_w, tool_h),
                "Move",
                UIAction("set_tool", ("move", ui_state.wall_orientation)),
                active=ui_state.tool == "move",
                enabled=not game_over and not ui_state.ai_thinking,
            ),
            Button(
                pygame.Rect(inner_x + tool_w + gap, tool_y, tool_w, tool_h),
                "Wall H",
                UIAction("set_tool", ("wall", "h")),
                active=ui_state.tool == "wall" and ui_state.wall_orientation == "h",
                enabled=not game_over and not ui_state.ai_thinking,
            ),
            Button(
                pygame.Rect(inner_x + 2 * (tool_w + gap), tool_y, tool_w, tool_h),
                "Wall V",
                UIAction("set_tool", ("wall", "v")),
                active=ui_state.tool == "wall" and ui_state.wall_orientation == "v",
                enabled=not game_over and not ui_state.ai_thinking,
            ),
        ]

        act_w = (inner_w - gap) // 2
        act_h = 40
        row1_y = 462
        row2_y = 510
        buttons.extend(
            [
                Button(
                    pygame.Rect(inner_x, row1_y, act_w, act_h),
                    "Undo",
                    UIAction("undo"),
                    enabled=can_undo and not ui_state.ai_thinking,
                ),
                Button(
                    pygame.Rect(inner_x + act_w + gap, row1_y, act_w, act_h),
                    "Redo",
                    UIAction("redo"),
                    enabled=can_redo and not ui_state.ai_thinking,
                ),
                Button(
                    pygame.Rect(inner_x, row2_y, act_w, act_h),
                    "Reset",
                    UIAction("reset"),
                    enabled=not ui_state.ai_thinking,
                ),
                Button(
                    pygame.Rect(inner_x + act_w + gap, row2_y, act_w, act_h),
                    "Menu",
                    UIAction("menu"),
                    enabled=not ui_state.ai_thinking,
                ),
            ]
        )
        return buttons

    def draw(
        self,
        surface: pygame.Surface,
        state: GameState,
        layout: BoardLayout,
        ui_state: UIState,
        buttons: list[Button],
        *,
        legal_pawn_targets: set[tuple[int, int]],
        player_labels: tuple[str, str],
        subtitle: str,
        distances: tuple[int, int],
        mouse_pos: tuple[int, int],
        show_human_hints: bool,
    ) -> None:
        surface.fill(PALETTE["bg"])
        self._draw_board(surface, state, layout, ui_state, legal_pawn_targets, show_human_hints)
        self._draw_hud(
            surface,
            state,
            ui_state,
            buttons,
            player_labels=player_labels,
            subtitle=subtitle,
            distances=distances,
            mouse_pos=mouse_pos,
        )

    def _draw_board(
        self,
        surface: pygame.Surface,
        state: GameState,
        layout: BoardLayout,
        ui_state: UIState,
        legal_pawn_targets: set[tuple[int, int]],
        show_human_hints: bool,
    ) -> None:
        pygame.draw.rect(surface, PALETTE["card"], layout.board_rect, border_radius=20)
        pygame.draw.rect(surface, PALETTE["card_border"], layout.board_rect, width=2, border_radius=20)

        groove_bg = layout.grid_rect.inflate(10, 10)
        pygame.draw.rect(surface, PALETTE["groove"], groove_bg, border_radius=12)

        size = state.board_size
        goal_p0 = state.goal_row(0)
        goal_p1 = state.goal_row(1)
        active_color = PALETTE["p0"] if state.current_player == 0 else PALETTE["p1"]
        active_soft = PALETTE["p0_soft"] if state.current_player == 0 else PALETTE["p1_soft"]

        for r in range(size):
            for c in range(size):
                rect = layout.cell_rect(r, c)
                if r == goal_p0:
                    fill = PALETTE["goal_p0"]
                elif r == goal_p1:
                    fill = PALETTE["goal_p1"]
                else:
                    fill = PALETTE["cell"]

                if (
                    show_human_hints
                    and state.winner is None
                    and ui_state.hover_move == ("move", (r, c))
                    and ui_state.hover_valid
                ):
                    fill = active_soft

                pygame.draw.rect(surface, fill, rect, border_radius=max(4, layout.cell // 10))
                pygame.draw.rect(
                    surface,
                    PALETTE["cell_border"],
                    rect,
                    width=1,
                    border_radius=max(4, layout.cell // 10),
                )

        if show_human_hints and state.winner is None:
            dot_radius = max(4, layout.cell // 7)
            for tr, tc in legal_pawn_targets:
                cx, cy = layout.cell_center(tr, tc)
                pygame.draw.circle(surface, active_color, (cx, cy), dot_radius)
                pygame.draw.circle(surface, (255, 255, 255), (cx, cy), max(2, dot_radius // 2))

        for r, c in state.horizontal_walls:
            self._draw_wall(surface, layout.wall_rect("h", r, c))
        for r, c in state.vertical_walls:
            self._draw_wall(surface, layout.wall_rect("v", r, c))

        if (
            show_human_hints
            and state.winner is None
            and isinstance(ui_state.hover_move, tuple)
            and len(ui_state.hover_move) == 3
            and ui_state.hover_move[0] == "wall"
        ):
            _, ori, (wr, wc) = ui_state.hover_move
            w_rect = layout.wall_rect(ori, wr, wc)
            ghost = pygame.Surface((w_rect.width, w_rect.height), pygame.SRCALPHA)
            color = PALETTE["ghost_ok"] if ui_state.hover_valid else PALETTE["ghost_bad"]
            pygame.draw.rect(ghost, color, ghost.get_rect(), border_radius=max(3, layout.gap // 3))
            surface.blit(ghost, w_rect.topleft)

        self._draw_pawn(surface, layout.cell_center(*state.pawns[0]), layout.cell, 0)
        self._draw_pawn(surface, layout.cell_center(*state.pawns[1]), layout.cell, 1)

    def _draw_wall(self, surface: pygame.Surface, rect: pygame.Rect) -> None:
        radius = max(3, min(rect.width, rect.height) // 3)
        pygame.draw.rect(surface, PALETTE["wall"], rect, border_radius=radius)
        inner = rect.inflate(-4, -4)
        if inner.width > 2 and inner.height > 2:
            pygame.draw.rect(surface, PALETTE["wall_highlight"], inner, width=1, border_radius=radius)

    def _draw_pawn(
        self,
        surface: pygame.Surface,
        center: tuple[int, int],
        cell_size: int,
        player: int,
    ) -> None:
        radius = max(9, int(cell_size * 0.34))
        fill = PALETTE["p0"] if player == 0 else PALETTE["p1"]
        ring = PALETTE["p0_dark"] if player == 0 else PALETTE["p1_dark"]
        cx, cy = center
        pygame.draw.circle(surface, (215, 204, 210), (cx, cy + 2), radius + 1)
        pygame.draw.circle(surface, ring, (cx, cy), radius)
        pygame.draw.circle(surface, fill, (cx, cy), max(4, radius - 3))
        pygame.draw.circle(surface, (255, 255, 255), (cx - radius // 4, cy - radius // 4), max(2, radius // 5))

    def _draw_hud(
        self,
        surface: pygame.Surface,
        state: GameState,
        ui_state: UIState,
        buttons: list[Button],
        *,
        player_labels: tuple[str, str],
        subtitle: str,
        distances: tuple[int, int],
        mouse_pos: tuple[int, int],
    ) -> None:
        pygame.draw.rect(surface, PALETTE["card"], self.hud_rect, border_radius=20)
        pygame.draw.rect(surface, PALETTE["card_border"], self.hud_rect, width=2, border_radius=20)

        x = self.hud_x + 18
        w = self.hud_w - 36

        title = self.font_title.render("QUORIDOR", True, PALETTE["text"])
        surface.blit(title, (x, 66))
        sub = self.font_small.render(subtitle, True, PALETTE["muted"])
        surface.blit(sub, (x, 98))

        # Turn badge
        badge_rect = pygame.Rect(x, 128, w, 46)
        if state.winner is not None:
            turn_bg = PALETTE["p0_soft"] if state.winner == 0 else PALETTE["p1_soft"]
            turn_dot = PALETTE["p0"] if state.winner == 0 else PALETTE["p1"]
            turn_label = f"Winner: {player_labels[state.winner]}"
        elif ui_state.ai_thinking:
            turn_bg = PALETTE["warn_bg"]
            turn_dot = PALETTE["warn_text"]
            turn_label = "AI Thinking..."
        else:
            turn_bg = PALETTE["p0_soft"] if state.current_player == 0 else PALETTE["p1_soft"]
            turn_dot = PALETTE["p0"] if state.current_player == 0 else PALETTE["p1"]
            turn_label = f"Turn: {player_labels[state.current_player]}"

        pygame.draw.rect(surface, turn_bg, badge_rect, border_radius=12)
        pygame.draw.circle(surface, turn_dot, (badge_rect.x + 20, badge_rect.centery), 8)
        t_surf = self.font_heading.render(turn_label, True, PALETTE["text"])
        surface.blit(t_surf, (badge_rect.x + 38, badge_rect.centery - t_surf.get_height() // 2))

        # Player status cards
        for idx, card_y in ((0, 190), (1, 294)):
            self._draw_player_card(
                surface,
                pygame.Rect(x, card_y, w, 92),
                player=idx,
                label=player_labels[idx],
                walls_left=state.walls_left[idx],
                walls_max=state.walls_per_player,
                dist=distances[idx],
                active=state.winner is None and state.current_player == idx,
                goal_hint="Goal: Bottom row" if idx == 0 else "Goal: Top row",
            )

        for button in buttons:
            draw_button(surface, button, self.font_btn, mouse_pos)

        # AI telemetry box
        stats_rect = pygame.Rect(x, 566, w, 34)
        pygame.draw.rect(surface, PALETTE["info_bg"], stats_rect, border_radius=8)
        stats_text = ui_state.last_ai_stats or "AI stats appear here after Medium / Hard moves"
        stats_surf = self.font_small.render(stats_text, True, PALETTE["muted"])
        surface.blit(stats_surf, stats_surf.get_rect(center=stats_rect.center))

        # Status / feedback message box
        tone_map = {
            "info": (PALETTE["info_bg"], PALETTE["info_text"]),
            "ok": (PALETTE["ok_bg"], PALETTE["ok_text"]),
            "error": (PALETTE["error_bg"], PALETTE["error_text"]),
            "warn": (PALETTE["warn_bg"], PALETTE["warn_text"]),
        }
        msg_bg, msg_fg = tone_map.get(ui_state.status_tone, tone_map["info"])
        msg_rect = pygame.Rect(x, 610, w, 62)
        pygame.draw.rect(surface, msg_bg, msg_rect, border_radius=10)
        lines = _wrap_text(ui_state.status_text, self.font_small, w - 20)[:3]
        total_h = len(lines) * 18
        ly = msg_rect.centery - total_h // 2
        for line in lines:
            surf = self.font_small.render(line, True, msg_fg)
            surface.blit(surf, (msg_rect.x + 12, ly))
            ly += 18

        hint = self.font_small.render("Ctrl+Z Undo  |  Ctrl+Y Redo  |  Tab H/V  |  R Reset", True, PALETTE["muted"])
        surface.blit(hint, hint.get_rect(centerx=self.hud_rect.centerx, y=682))

    def _draw_player_card(
        self,
        surface: pygame.Surface,
        rect: pygame.Rect,
        *,
        player: int,
        label: str,
        walls_left: int,
        walls_max: int,
        dist: int,
        active: bool,
        goal_hint: str,
    ) -> None:
        color = PALETTE["p0"] if player == 0 else PALETTE["p1"]
        border = color if active else PALETTE["card_border"]
        pygame.draw.rect(surface, PALETTE["cell"], rect, border_radius=12)
        pygame.draw.rect(surface, border, rect, width=2 if active else 1, border_radius=12)

        pygame.draw.circle(surface, color, (rect.x + 20, rect.y + 24), 8)
        name_surf = self.font_body.render(label, True, PALETTE["text"])
        surface.blit(name_surf, (rect.x + 36, rect.y + 13))

        goal_surf = self.font_small.render(f"{goal_hint}  |  Path: {dist}", True, PALETTE["muted"])
        surface.blit(goal_surf, (rect.x + 14, rect.y + 39))

        walls_surf = self.font_small.render(f"Walls: {walls_left}/{walls_max}", True, PALETTE["text"])
        surface.blit(walls_surf, (rect.x + 14, rect.y + 62))

        if walls_max > 0:
            bar_start_x = rect.x + 114
            avail_w = rect.right - bar_start_x - 14
            gap = 3
            bar_w = max(5, min(11, (avail_w - (walls_max - 1) * gap) // walls_max))
            for i in range(walls_max):
                bx = bar_start_x + i * (bar_w + gap)
                b_rect = pygame.Rect(bx, rect.y + 65, bar_w, 12)
                fill = PALETTE["wall"] if i < walls_left else PALETTE["groove"]
                pygame.draw.rect(surface, fill, b_rect, border_radius=2)