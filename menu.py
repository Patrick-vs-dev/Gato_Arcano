
from pathlib import Path
import pygame


class Menu:

    def __init__(self, window, audio_manager=None):
        self.window = window
        self.audio_manager = audio_manager
        self.hovered_action = None
        self.width, self.height = window.get_size()

        # Caminho principal dos assets
        self.assets_path = (
            Path(__file__).resolve().parent
            / "assets"
            / "imagens"
            / "menu"
        )

        # Carregamento do cenário
        self.background = self.load_image("background.png")
        self.background = pygame.transform.scale(
            self.background, (self.width, self.height)
        )

        # Carregamento do logotipo
        logo = self.load_image("logo.png")
        self.logo = self.fit_image(logo, (420, 230))
        self.logo_rect = self.logo.get_rect(
            center=(self.width // 2, 125)
        )

        # Carregamento dos frames do gato
        self.cat_frames = []

        for number in range(1, 5):
            image = self.load_image(
                f"gato/gato_{number:02d}.png"
            )

            image = self.fit_image(image, (310, 270))
            self.cat_frames.append(image)

        # Controle da animação
               # Controle da animação
        self.current_frame = 0
        self.animation_timer = 0.0

        self.frame_durations = [1.5, 0.15, 0.15, 0.20]

        self.cat_rect = self.cat_frames[0].get_rect(
            bottomleft=(35, self.height - 205)
        )


        # Carregamento dos botões
        self.buttons = {}

        button_names = {
            "start": "jogar",
            "duo": "modo_duo",
            "scores": "historico_pontos",
            "credits": "agradecimentos"
        }

        self.button_positions = {}

        button_width = 430
        button_height = 90

        start_y = 265
        spacing = 100

        for index, (action, filename) in enumerate(
            button_names.items()
        ):

            normal = self.load_image(
                f"botoes/{filename}_normal.png"
            )

            hover = self.load_image(
                f"botoes/{filename}_hover.png"
            )

            # Padroniza as dimensões dos botões
            normal = pygame.transform.scale(
                normal, (button_width, button_height)
            )

            hover = pygame.transform.scale(
                hover, (button_width, button_height)
            )

            self.buttons[action] = {
                "normal": normal,
                "hover": hover
            }

            rect = pygame.Rect(
                0,
                start_y + index * spacing,
                button_width,
                button_height
            )

            rect.centerx = self.width // 2

            self.button_positions[action] = rect

    def load_image(self, filename):
        path = self.assets_path / filename

        if not path.exists():
            raise FileNotFoundError(
                f"Imagem não encontrada: {path}"
            )

        return pygame.image.load(path).convert_alpha()

    def fit_image(self, image, max_size):
        original_width, original_height = image.get_size()

        max_width, max_height = max_size

        scale = min(
            max_width / original_width,
            max_height / original_height
        )

        new_size = (
            int(original_width * scale),
            int(original_height * scale)
        )

        return pygame.transform.scale(image, new_size)

    
    def run(self, events, dt):

        # Atualiza a animação do gato
        self.animation_timer += dt

        if self.animation_timer >= self.frame_durations[self.current_frame]:

            self.animation_timer = 0.0

            self.current_frame = (
                self.current_frame + 1
            ) % len(self.cat_frames)

        # Detecta os eventos do teclado e mouse
        for event in events:

            if event.type == pygame.KEYDOWN:

                if event.key == pygame.K_ESCAPE:
                    return "quit"

            if event.type == pygame.MOUSEBUTTONDOWN:

                if event.button == 1:

                    for action, rect in self.button_positions.items():

                        if rect.collidepoint(event.pos):
                            if self.audio_manager:
                                self.audio_manager.play_effect("interface.confirmar")
                            return action

        return None

    def draw(self, mouse_position=None):

        # Cenário
        self.window.blit(self.background, (0, 0))

        # Logotipo
        self.window.blit(self.logo, self.logo_rect)

        # Gato animado
        current_cat = self.cat_frames[self.current_frame]

        self.window.blit(current_cat, self.cat_rect)

        # Botões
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
