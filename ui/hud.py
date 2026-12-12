from pathlib import Path

import pygame


class GameHUD:
    """Interface da fase: vidas, pontuação, pausa e controle de volume."""

    UI_SCALE = 0.80  # Redução uniforme de 20% dos assets da interface.

    def __init__(self, screen: pygame.Surface, assets_root: Path, mode: str,
                 audio_manager=None, players=None):
        self.screen = screen
        self.width, self.height = screen.get_size()
        self.mode = mode
        self.audio_manager = audio_manager
        self.players = players or []
        self.ui_root = assets_root / "Assets_UI_Gato_Arcano"
        self.controls_root = assets_root / "Assets_UI_Controles_Gato_Arcano"

        def scaled(size: tuple[int, int]) -> tuple[int, int]:
            return (round(size[0] * self.UI_SCALE),
                    round(size[1] * self.UI_SCALE))

        # Barras de vida: mesmo tamanho nos dois modos.
        self.life_images = {
            3: self._load(self.ui_root / "vidas" / "vidas_1.png", scaled((210, 101))),
            2: self._load(self.ui_root / "vidas" / "vidas_2.png", scaled((210, 101))),
            1: self._load(self.ui_root / "vidas" / "vidas_3.png", scaled((210, 101))),
            0: self._load(self.ui_root / "vidas" / "vidas_4.png", scaled((210, 101))),
        }

        portraits_dir = self.ui_root / "vidas"
        self.portraits = {
            "pink": self._load(portraits_dir / "rosto_gato_rosa.png", scaled((58, 58))),
            "black": self._load(portraits_dir / "rosto_gato_preto.png", scaled((58, 58))),
        }

        # Contador de pontos.
        self.score_frame = self._load(
            self.ui_root / "contador_pontos" / "moldura_contador.png",
            scaled((230, 102)),
        )
        self.digits = {
            number: self._load(
                self.ui_root / "contador_pontos" / "numeros" / f"numero_{number}.png",
                scaled((19, 23)),
            )
            for number in range(10)
        }

        # Controles no canto superior direito.
        controls = self.controls_root / "controles"
        icon_size = scaled((62, 68))
        self.icons = {
            "pause": self._load(controls / "pause.png", icon_size),
            "play": self._load(controls / "play.png", icon_size),
            "mute": self._load(controls / "volume_mudo.png", icon_size),
            "low": self._load(controls / "volume_baixo.png", icon_size),
            "medium": self._load(controls / "volume_medio.png", icon_size),
            "high": self._load(controls / "volume_alto.png", icon_size),
        }

        pause_dir = self.controls_root / "painel_pausado"
        menu_dir = self.controls_root / "botoes_menu"
        # Painel um pouco mais compacto; botões maiores e em coluna.
        self.pause_panel = self._load(
            pause_dir / "painel_pausado.png", scaled((430, 245))
        )
        self.pause_buttons = {
            "resume": self._load(menu_dir / "continuar.png", scaled((170, 38))),
            "restart": self._load(menu_dir / "reiniciar.png", scaled((170, 38))),
            "menu": self._load(menu_dir / "menu_principal.png", scaled((170, 38))),
        }

        # Dois ícones no canto superior direito, sem sobreposição.
        self.pause_rect = self.icons["pause"].get_rect(
            topright=(self.width - 12, 10)
        )
        self.volume_rect = self.icons["high"].get_rect(
            topright=(self.pause_rect.left - 8, 10)
        )

        # Vidas ficam lado a lado no duo.
        portrait_width = self.portraits["pink"].get_width()
        self.life_positions = [(12 + portrait_width + 8, 8)]
        self.portrait_positions = [(12, 25)]
        if self.mode == "duo":
            life_width = self.life_images[3].get_width()
            second_x = self.life_positions[0][0] + life_width + 18
            self.life_positions.append((second_x + portrait_width + 8, 8))
            self.portrait_positions.append((second_x, 25))

        self.score_rect = self.score_frame.get_rect(
            midtop=(self.width // 2, 5)
        )

        self.pause_panel_rect = self.pause_panel.get_rect(
            center=(self.width // 2, self.height // 2)
        )
        center_x = self.pause_panel_rect.centerx
        center_y = self.pause_panel_rect.centery
        button_spacing = self.pause_buttons["resume"].get_height() + 9
        # Os três botões ficam abaixo do título "PAUSADO".
        # O deslocamento mantém o último botão dentro do painel.
        buttons_start_y = center_y + 2
        self.pause_button_rects = {
            "resume": self.pause_buttons["resume"].get_rect(
                center=(center_x, buttons_start_y)
            ),
            "restart": self.pause_buttons["restart"].get_rect(
                center=(center_x, buttons_start_y + button_spacing)
            ),
            "menu": self.pause_buttons["menu"].get_rect(
                center=(center_x, buttons_start_y + 2 * button_spacing)
            ),
        }

        self.volume_level = (
            self.audio_manager.volume_level if self.audio_manager is not None else 3
        )  # 0=mudo, 1=baixo, 2=médio, 3=alto.
        self.paused = False
        self.hovered_control = None

        # Limite superior da área jogável: abaixo da base de todos os
        # elementos da HUD, com uma margem de segurança.
        ui_bottom = max(
            max(y + self.life_images[3].get_height() for _, y in self.life_positions),
            self.score_rect.bottom,
            self.pause_rect.bottom,
            self.volume_rect.bottom,
        )
        self.playable_top = ui_bottom + 12

    def _load(self, path: Path, size: tuple[int, int]) -> pygame.Surface:
        if not path.is_file():
            raise FileNotFoundError(f"Asset da interface não encontrado: {path}")
        image = pygame.image.load(str(path)).convert_alpha()
        return pygame.transform.smoothscale(image, size)

    def handle_event(self, event: pygame.event.Event) -> str | None:
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.paused:
                for action, rect in self.pause_button_rects.items():
                    if rect.collidepoint(event.pos):
                        if action == "resume":
                            self.paused = False
                            return "resume"
                        if action == "restart":
                            return "restart"
                        if action == "menu":
                            return "menu"
                return None

            if self.pause_rect.collidepoint(event.pos):
                self.paused = True
                return "pause"

            if self.volume_rect.collidepoint(event.pos):
                self.volume_level = (self.volume_level + 1) % 4
                self._apply_volume()
                return "volume"

        return None

    def _apply_volume(self) -> None:
        volume = (0.0, 0.25, 0.60, 1.0)[self.volume_level]
        if self.audio_manager is not None:
            self.audio_manager.set_volume_level(self.volume_level)
        elif pygame.mixer.get_init():
            pygame.mixer.music.set_volume(volume)

    def update_hover(self, mouse_position: tuple[int, int]) -> None:
        if self.paused:
            self.hovered_control = next(
                (
                    action
                    for action, rect in self.pause_button_rects.items()
                    if rect.collidepoint(mouse_position)
                ),
                None,
            )
        else:
            self.hovered_control = (
                "pause" if self.pause_rect.collidepoint(mouse_position)
                else "volume" if self.volume_rect.collidepoint(mouse_position)
                else None
            )

    def draw(self, score: int, players: list) -> None:
        # Vidas: no duo, os dois indicadores ficam na mesma linha.
        for index, player in enumerate(players):
            self._draw_lives(player.lives, self.life_positions[index])
            portrait = self.portraits[player.character_type]
            self.screen.blit(portrait, self.portrait_positions[index])

        # Contador central.
        self.screen.blit(self.score_frame, self.score_rect)
        score_text = str(max(0, int(score)))
        digit_width = self.digits[0].get_width()
        digit_height = self.digits[0].get_height()
        gap = max(1, round(2 * self.UI_SCALE))
        total_width = len(score_text) * digit_width + (len(score_text) - 1) * gap
        start_x = self.score_rect.centerx - total_width // 2
        digit_y = self.score_rect.centery - digit_height // 2

        for index, character in enumerate(score_text):
            self.screen.blit(
                self.digits[int(character)],
                (start_x + index * (digit_width + gap), digit_y),
            )

        pause_icon = self.icons["play" if self.paused else "pause"]
        volume_key = ("mute", "low", "medium", "high")[self.volume_level]
        self.screen.blit(pause_icon, self.pause_rect)
        self.screen.blit(self.icons[volume_key], self.volume_rect)

        if self.paused:
            self._draw_pause_panel()

    def _draw_lives(self, lives: int, position: tuple[int, int]) -> None:
        image = self.life_images[max(0, min(3, lives))]
        self.screen.blit(image, position)

    def _draw_pause_panel(self) -> None:
        shade = pygame.Surface((self.width, self.height), pygame.SRCALPHA)
        shade.fill((12, 7, 28, 165))
        self.screen.blit(shade, (0, 0))
        self.screen.blit(self.pause_panel, self.pause_panel_rect)

        for action, rect in self.pause_button_rects.items():
            image = self.pause_buttons[action]
            if action == self.hovered_control:
                image = pygame.transform.smoothscale(
                    image,
                    (round(image.get_width() * 1.06),
                     round(image.get_height() * 1.06)),
                )
                draw_rect = image.get_rect(center=rect.center)
            else:
                draw_rect = rect
            self.screen.blit(image, draw_rect)
