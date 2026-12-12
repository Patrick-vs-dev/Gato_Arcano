from pathlib import Path
import pygame


class Menu:
    """Menu principal e telas informativas Como Jogar/Agradecimentos."""

    def __init__(self, window, audio_manager=None, score_manager=None):
        self.window = window
        self.audio_manager = audio_manager
        self.score_manager = score_manager
        self.hovered_action = None
        self.width, self.height = window.get_size()
        self.volume_level = (
            self.audio_manager.volume_level if self.audio_manager is not None else 3
        )
        self.view = "main"
        self.selected_character = "pink"

        self.assets_path = (
            Path(__file__).resolve().parent / "assets" / "imagens" / "menu"
        )

        self.background = self._load("background.png")
        self.background = self._cover(self.background)

        self.info_backgrounds = {
            "how_to": self._cover(self._load("background_como_jogar.png")),
            # O nome do arquivo foi mantido exatamente como está no ZIP.
            "credits": self._cover(self._load("background_agradecimnto.png")),
        }

        back_candidates = list((self.assets_path / "botoes").glob("Bota*.png"))
        if not back_candidates:
            raise FileNotFoundError(
                f"Botão Voltar não encontrado em {self.assets_path / 'botoes'}"
            )
        back_image = pygame.image.load(str(back_candidates[0])).convert_alpha()
        self.back_button = pygame.transform.smoothscale(back_image, (270, 90))
        self.back_rect = self.back_button.get_rect(
            center=(self.width // 2, round(self.height * 0.91))
        )

        logo = self._load("logo.png")
        self.logo = self.fit_image(logo, (420, 230))
        self.logo_rect = self.logo.get_rect(center=(self.width // 2, 125))

        self.cat_frames = []
        for number in range(1, 5):
            image = self._load(f"gato/gato_{number:02d}.png")
            self.cat_frames.append(self.fit_image(image, (310, 270)))

        self.current_frame = 0
        self.animation_timer = 0.0
        self.frame_durations = [1.5, 0.15, 0.15, 0.20]
        self.cat_rect = self.cat_frames[0].get_rect(
            bottomleft=(35, self.height - 205)
        )

        self.character_frames = {
            "pink": self.cat_frames,
            "black": [
                self.fit_image(
                    self._load(f"gato preto/gato_sombrio_{number:02d}_" +
                               suffix + ".png"),
                    (310, 270),
                )
                for number, suffix in (
                    (1, "olho_aberto"), (2, "piscando"),
                    (3, "sorrindo"), (4, "olhando")
                )
            ],
        }
        self.arrow_left = self.fit_image(
            self._load("Flecha de Pedra com Musgo.png"), (76, 58)
        )
        self.arrow_right = self.fit_image(
            self._load("Seta de Pedra com Musgo Pixelado.png"), (76, 58)
        )
        self.arrow_left_rect = self.arrow_left.get_rect(
            midright=(self.cat_rect.centerx - 12, self.cat_rect.bottom + 34)
        )
        self.arrow_right_rect = self.arrow_right.get_rect(
            midleft=(self.cat_rect.centerx + 12, self.cat_rect.bottom + 34)
        )

        # A ordem mantém os botões principais juntos e inclui Como Jogar.
        self.button_assets = {
            "start": ("botoes/jogar_normal.png", "botoes/jogar_hover.png"),
            "duo": ("botoes/modo_duo_normal.png", "botoes/modo_duo_hover.png"),
            "how_to": (
                "botoes/botao_como_jogar_escuro.png",
                "botoes/botao_como_jogar_claro.png",
            ),
            "scores": (
                "botoes/historico_pontos_normal.png",
                "botoes/historico_pontos_hover.png",
            ),
            "credits": (
                "botoes/agradecimentos_normal.png",
                "botoes/agradecimentos_hover.png",
            ),
        }

        self.buttons = {}
        self.button_positions = {}

        # Tamanho padrão dos quatro botões principais.
        button_width, button_height = 400, 76

        # Tamanho exclusivo do botão Como Jogar.
        how_to_width, how_to_height = 460, 76

        start_y, spacing = 238, 84

        for index, (action, (normal_file, hover_file)) in enumerate(
            self.button_assets.items()
        ):
            if action == "how_to":
                current_width, current_height = how_to_width, how_to_height
            else:
                current_width, current_height = button_width, button_height

            normal = pygame.transform.smoothscale(
                self._load(normal_file), (current_width, current_height)
            )
            hover = pygame.transform.smoothscale(
                self._load(hover_file), (current_width, current_height)
            )

            self.buttons[action] = {"normal": normal, "hover": hover}

            rect = normal.get_rect(
                center=(
                    self.width // 2,
                    start_y + index * spacing + current_height // 2
                )
            )
            self.button_positions[action] = rect

        controls_root = self.assets_path
        self.volume_icons = {}
        for key, filename in {
            "mute": "volume_mudo.png",
            "low": "volume_baixo.png",
            "medium": "volume_medio.png",
            "high": "volume_alto.png",
        }.items():
            image = pygame.image.load(str(controls_root / filename)).convert_alpha()
            self.volume_icons[key] = pygame.transform.smoothscale(image, (54, 58))
        self.volume_rect = self.volume_icons["high"].get_rect(
            topright=(self.width - 24, 22)
        )

    def _load(self, filename):
        path = self.assets_path / filename
        if not path.is_file():
            raise FileNotFoundError(f"Imagem não encontrada: {path}")
        return pygame.image.load(str(path)).convert_alpha()

    def _cover(self, image):
        """Ajusta o background à tela inteira sem recortar nenhuma parte."""
        return pygame.transform.smoothscale(image, (self.width, self.height))

    def fit_image(self, image, max_size):
        original_width, original_height = image.get_size()
        max_width, max_height = max_size
        scale = min(max_width / original_width, max_height / original_height)
        new_size = (
            max(1, int(original_width * scale)),
            max(1, int(original_height * scale)),
        )
        return pygame.transform.smoothscale(image, new_size)

    def run(self, events, dt):
        if self.view != "main":
            for event in events:
                if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                    self.view = "main"
                    return None
                if (
                    event.type == pygame.MOUSEBUTTONDOWN
                    and event.button == 1
                    and self.back_rect.collidepoint(event.pos)
                ):
                    if self.audio_manager:
                        self.audio_manager.play_effect("interface.voltar")
                    self.view = "main"
                    return None
            return None

        self.animation_timer += dt
        if self.animation_timer >= self.frame_durations[self.current_frame]:
            self.animation_timer = 0.0
            self.current_frame = (self.current_frame + 1) % len(self.cat_frames)

        for event in events:
            if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                return "quit"

            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                if self.arrow_left_rect.collidepoint(event.pos) or self.arrow_right_rect.collidepoint(event.pos):
                    self.selected_character = (
                        "black" if self.selected_character == "pink" else "pink"
                    )
                    if self.audio_manager:
                        self.audio_manager.play_effect("interface.selecionar")
                    return None

                if self.volume_rect.collidepoint(event.pos):
                    self.volume_level = (self.volume_level + 1) % 4
                    if self.audio_manager:
                        self.audio_manager.set_volume_level(self.volume_level)
                    return None

                for action, rect in self.button_positions.items():
                    if rect.collidepoint(event.pos):
                        if action == "how_to":
                            self.view = "how_to"
                            return None
                        if action == "credits":
                            self.view = "credits"
                            return None
                        if action == "scores":
                            self.view = "scores"
                            return None
                        if self.audio_manager:
                            self.audio_manager.play_effect("interface.confirmar")
                        return action

        return None

    def draw(self, mouse_position=None):
        if self.view == "scores":
            self.window.blit(self.background, (0, 0))
            overlay = pygame.Surface((self.width, self.height), pygame.SRCALPHA)
            overlay.fill((18, 5, 38, 190))
            self.window.blit(overlay, (0, 0))

            panel_width = min(820, self.width - 100)
            panel_height = min(500, self.height - 150)
            panel = pygame.Rect(0, 0, panel_width, panel_height)
            panel.center = (self.width // 2, self.height // 2 - 20)
            pygame.draw.rect(self.window, (48, 13, 78), panel, border_radius=24)
            pygame.draw.rect(self.window, (238, 166, 63), panel, 4, border_radius=24)

            title_font = pygame.font.Font(None, 58)
            row_font = pygame.font.Font(None, 36)
            small_font = pygame.font.Font(None, 27)
            title = title_font.render("HISTORICO DE PONTUACOES", True, (255, 211, 112))
            self.window.blit(title, title.get_rect(center=(panel.centerx, panel.top + 48)))

            records = self.score_manager.get_scores() if self.score_manager else []
            if not records:
                empty = row_font.render("Nenhuma partida registrada ainda.", True, (245, 225, 255))
                self.window.blit(empty, empty.get_rect(center=(panel.centerx, panel.centery)))
            else:
                header_y = panel.top + 100
                headers = [("POS.", panel.left + 75), ("MODO", panel.left + 190),
                           ("PONTUACAO", panel.centerx + 20), ("DATA", panel.right - 120)]
                for label, x in headers:
                    surf = small_font.render(label, True, (255, 194, 94))
                    self.window.blit(surf, surf.get_rect(center=(x, header_y)))
                for index, record in enumerate(records[:8]):
                    y = header_y + 42 + index * 39
                    values = [
                        (str(index + 1), panel.left + 75),
                        (str(record.get("mode", "SOLO")).upper(), panel.left + 190),
                        (f"{int(record.get('score', 0)):,}".replace(",", "."), panel.centerx + 20),
                        (str(record.get("date", "--/--/----")), panel.right - 120),
                    ]
                    for value, x in values:
                        surf = row_font.render(value, True, (250, 239, 255))
                        self.window.blit(surf, surf.get_rect(center=(x, y)))

            self.window.blit(self.back_button, self.back_rect)
            return

        if self.view != "main":
            self.window.blit(self.info_backgrounds[self.view], (0, 0))
            self.window.blit(self.back_button, self.back_rect)
            if self.back_rect.collidepoint(mouse_position or pygame.mouse.get_pos()):
                pygame.draw.rect(
                    self.window, (255, 220, 130), self.back_rect, 2,
                    border_radius=12
                )
            return

        self.window.blit(self.background, (0, 0))
        self.window.blit(self.logo, self.logo_rect)
        selected_frames = self.character_frames[self.selected_character]
        self.window.blit(selected_frames[self.current_frame], self.cat_rect)
        self.window.blit(self.arrow_left, self.arrow_left_rect)
        self.window.blit(self.arrow_right, self.arrow_right_rect)

        volume_key = ("mute", "low", "medium", "high")[self.volume_level]
        self.window.blit(self.volume_icons[volume_key], self.volume_rect)

        if mouse_position is None:
            mouse_position = pygame.mouse.get_pos()

        for action, rect in self.button_positions.items():
            if rect.collidepoint(mouse_position):
                if self.hovered_action != action and self.audio_manager:
                    self.audio_manager.play_effect("interface.selecionar")
                self.hovered_action = action
                image = self.buttons[action]["hover"]
            else:
                if self.hovered_action == action:
                    self.hovered_action = None
                image = self.buttons[action]["normal"]
            self.window.blit(image, rect)

        # Controles resumidos na tela principal, ao lado dos botoes.
        self._draw_control_card(
            "GATO ROSA",
            "MOVIMENTAR: SETAS",
            "ATIRAR: ESPACO",
            y=300,
        )
        self._draw_control_card(
            "GATO PRETO",
            "MOVIMENTAR: W A S D",
            "ATIRAR: F",
            y=465,
        )

    def _draw_control_card(self, title, movement, shooting, y):
        card_width = min(370, self.width - 40)
        card_height = 132
        card_x = self.width - card_width - 28

        # Fundo escuro semitransparente para manter a leitura sobre o background.
        card_surface = pygame.Surface(
            (card_width, card_height), pygame.SRCALPHA
        )
        card_surface.fill((27, 10, 48, 218))
        self.window.blit(card_surface, (card_x, y))

        card_rect = pygame.Rect(card_x, y, card_width, card_height)
        pygame.draw.rect(
            self.window,
            (238, 178, 83),
            card_rect,
            width=3,
            border_radius=14,
        )

        title_font = pygame.font.Font(None, 32)
        control_font = pygame.font.Font(None, 27)

        title_surface = title_font.render(title, True, (255, 211, 112))
        movement_surface = control_font.render(movement, True, (255, 255, 255))
        shooting_surface = control_font.render(shooting, True, (255, 255, 255))

        self.window.blit(
            title_surface,
            title_surface.get_rect(center=(card_rect.centerx, y + 27)),
        )
        self.window.blit(movement_surface, (card_x + 18, y + 58))
        self.window.blit(shooting_surface, (card_x + 18, y + 91))
