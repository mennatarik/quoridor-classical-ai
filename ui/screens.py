"""Menu setup screen and game-over overlay."""

from __future__ import annotations

from dataclasses import dataclass

import pygame

from engine.state import BOARD_SIZES, MAX_WALLS_PER_PLAYER, MIN_WALLS_PER_PLAYER

from .controls import Button, UIAction
from .renderer import PALETTE, WINDOW_HEIGHT, WINDOW_WIDTH, draw_button, load_font


@dataclass
class GameConfig:
    mode: str = "pve"  # "pvp" or "pve"
    ai_level: str = "medium"  # "random", "greedy", "medium", "hard"
    board_size: int = 9
    walls_per_player: int = 10
    human_player: int = 0  # 0 (top) or 1 (bottom)


AI_OPTIONS = (
    ("random", "Easy (Random)"),
    ("greedy", "Easy (Greedy)"),
    ("medium", "Medium (Minimax)"),
    ("hard", "Hard (Alpha-Beta)"),
)


def ai_display_name(level: str) -> str:
    for key, label in AI_OPTIONS:
        if key == level:
            return label
    return level.title()


class MenuScreen:
    def __init__(self) -> None:
        self.font_title = load_font(38, bold=True)
        self.font_sub = load_font(16, bold=False)
        self.font_label = load_font(15, bold=True)
        self.font_btn = load_font(14, bold=True)
        self.font_small = load_font(13, bold=False)
        self.card_rect = pygame.Rect((WINDOW_WIDTH - 680) // 2, 74, 680, 612)

    def build_buttons(self, config: GameConfig) -> list[Button]:
        cx = self.card_rect.centerx
        left = self.card_rect.x + 56
        full_w = self.card_rect.width - 112
        gap = 10
        buttons: list[Button] = []

        # Game mode
        mode_w = (full_w - gap) // 2
        buttons.append(
            Button(
                pygame.Rect(left, 224, mode_w, 42),
                "Human vs Human",
                UIAction("set_mode", "pvp"),
                active=config.mode == "pvp",
            )
        )
        buttons.append(
            Button(
                pygame.Rect(left + mode_w + gap, 224, mode_w, 42),
                "Human vs AI",
                UIAction("set_mode", "pve"),
                active=config.mode == "pve",
            )
        )

        # AI difficulty (2 x 2 grid)
        ai_w = (full_w - gap) // 2
        pve_enabled = config.mode == "pve"
        for idx, (key, label) in enumerate(AI_OPTIONS):
            col = idx % 2
            row = idx // 2
            buttons.append(
                Button(
                    pygame.Rect(left + col * (ai_w + gap), 312 + row * 48, ai_w, 40),
                    label,
                    UIAction("set_ai", key),
                    active=pve_enabled and config.ai_level == key,
                    enabled=pve_enabled,
                )
            )

        # Play as side (PvE)
        side_w = (full_w - gap) // 2
        buttons.append(
            Button(
                pygame.Rect(left, 444, side_w, 38),
                "Player 0 (Top)",
                UIAction("set_side", 0),
                active=pve_enabled and config.human_player == 0,
                enabled=pve_enabled,
            )
        )
        buttons.append(
            Button(
                pygame.Rect(left + side_w + gap, 444, side_w, 38),
                "Player 1 (Bottom)",
                UIAction("set_side", 1),
                active=pve_enabled and config.human_player == 1,
                enabled=pve_enabled,
            )
        )

        # Board size
        size_w = (full_w - 3 * gap) // 4
        for idx, size in enumerate(BOARD_SIZES):
            buttons.append(
                Button(
                    pygame.Rect(left + idx * (size_w + gap), 524, size_w, 40),
                    f"{size} x {size}",
                    UIAction("set_size", size),
                    active=config.board_size == size,
                )
            )

        # Walls per player stepper
        buttons.append(
            Button(
                pygame.Rect(left, 606, 48, 40),
                "-",
                UIAction("adjust_walls", -1),
                enabled=config.walls_per_player > MIN_WALLS_PER_PLAYER,
            )
        )
        buttons.append(
            Button(
                pygame.Rect(left + 128, 606, 48, 40),
                "+",
                UIAction("adjust_walls", 1),
                enabled=config.walls_per_player < MAX_WALLS_PER_PLAYER,
            )
        )

        # Start match CTA
        buttons.append(
            Button(
                pygame.Rect(self.card_rect.right - 56 - 240, 600, 240, 50),
                "Start Match",
                UIAction("start"),
                variant="primary",
            )
        )
        return buttons

    def handle_event(self, event: pygame.event.Event, config: GameConfig) -> UIAction | None:
        if event.type == pygame.QUIT:
            return UIAction("quit")
        if event.type == pygame.KEYDOWN and event.key == pygame.K_RETURN:
            return UIAction("start")
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for button in self.build_buttons(config):
                if button.contains(event.pos):
                    return button.action
        return None

    def draw(
        self,
        surface: pygame.Surface,
        config: GameConfig,
        mouse_pos: tuple[int, int],
    ) -> None:
        surface.fill(PALETTE["bg"])
        pygame.draw.rect(surface, PALETTE["card"], self.card_rect, border_radius=24)
        pygame.draw.rect(surface, PALETTE["card_border"], self.card_rect, width=2, border_radius=24)

        left = self.card_rect.x + 56
        cx = self.card_rect.centerx

        title = self.font_title.render("QUORIDOR", True, PALETTE["text"])
        surface.blit(title, title.get_rect(centerx=cx, y=104))
        sub = self.font_sub.render("CSE472s  |  Classical AI Search & Heuristic Agent", True, PALETTE["muted"])
        surface.blit(sub, sub.get_rect(centerx=cx, y=152))

        pygame.draw.line(
            surface,
            PALETTE["card_border"],
            (left, 188),
            (self.card_rect.right - 56, 188),
            1,
        )

        labels = (
            (198, "Game Mode"),
            (286, "AI Difficulty"),
            (418, "Your Side (Human vs AI)"),
            (498, "Board Size"),
            (580, f"Walls per Player ({MIN_WALLS_PER_PLAYER}-{MAX_WALLS_PER_PLAYER})"),
        )
        for ly, text in labels:
            surface.blit(self.font_label.render(text, True, PALETTE["text"]), (left, ly))

        # Walls count pill
        val_rect = pygame.Rect(left + 56, 606, 64, 40)
        pygame.draw.rect(surface, PALETTE["cell"], val_rect, border_radius=10)
        pygame.draw.rect(surface, PALETTE["card_border"], val_rect, width=1, border_radius=10)
        val_surf = self.font_label.render(str(config.walls_per_player), True, PALETTE["text"])
        surface.blit(val_surf, val_surf.get_rect(center=val_rect.center))

        for button in self.build_buttons(config):
            draw_button(surface, button, self.font_btn, mouse_pos)

        footer = self.font_small.render(
            "PvP Undo: 1 ply  |  PvE Undo: 2 plies  |  Shortcuts: Ctrl+Z / Ctrl+Y / Tab / R",
            True,
            PALETTE["muted"],
        )
        surface.blit(footer, footer.get_rect(centerx=cx, y=706))


def build_game_over_buttons() -> list[Button]:
    cx, cy = 44 + 332, WINDOW_HEIGHT // 2
    return [
        Button(
            pygame.Rect(cx - 170, cy + 28, 160, 44),
            "Play Again",
            UIAction("reset"),
            variant="primary",
        ),
        Button(
            pygame.Rect(cx + 10, cy + 28, 160, 44),
            "Main Menu",
            UIAction("menu"),
        ),
    ]


def draw_game_over_overlay(
    surface: pygame.Surface,
    *,
    winner_label: str,
    winner_player: int,
    plies: int,
    buttons: list[Button],
    mouse_pos: tuple[int, int],
) -> None:
    board_area_rect = pygame.Rect(44, 48, 664, 664)
    overlay = pygame.Surface((board_area_rect.width, board_area_rect.height), pygame.SRCALPHA)
    pygame.draw.rect(overlay, (248, 244, 246, 200), overlay.get_rect(), border_radius=20)
    surface.blit(overlay, board_area_rect.topleft)

    card = pygame.Rect(board_area_rect.centerx - 210, board_area_rect.centery - 102, 420, 204)
    pygame.draw.rect(surface, PALETTE["card"], card, border_radius=20)
    accent = PALETTE["p0"] if winner_player == 0 else PALETTE["p1"]
    pygame.draw.rect(surface, accent, card, width=3, border_radius=20)

    font_big = load_font(28, bold=True)
    font_sub = load_font(15, bold=False)
    font_btn = load_font(14, bold=True)

    heading = font_big.render(f"{winner_label} Wins!", True, PALETTE["text"])
    surface.blit(heading, heading.get_rect(centerx=card.centerx, y=card.y + 34))

    info = font_sub.render(f"Match finished in {plies} plies. Press Ctrl+Z to undo.", True, PALETTE["muted"])
    surface.blit(info, info.get_rect(centerx=card.centerx, y=card.y + 82))

    for button in buttons:
        draw_button(surface, button, font_btn, mouse_pos)