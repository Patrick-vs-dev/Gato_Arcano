import pygame

from levels.level_1 import LOGICAL_HEIGHT, LOGICAL_WIDTH, Level1
from menu import Menu


class Game:
    """Controla janela, escala lógica e estados principais do jogo."""

    def __init__(self):
        pygame.init()

        self.logical_size = (LOGICAL_WIDTH, LOGICAL_HEIGHT)
        self.display_size = self._get_display_size()

        # A janela usa a resolução atual do monitor; o jogo é desenhado
        # em uma resolução lógica 16:9 e escalado sem distorcer os sprites.
        self.window = pygame.display.set_mode(
            self.display_size,
            pygame.FULLSCREEN,
        )
        pygame.display.set_caption("Gato Arcano")

        self.canvas = pygame.Surface(self.logical_size).convert()
        self.clock = pygame.time.Clock()

        self.score = 0
        self.lives = 3
        self.state = "menu"
        self.level = None
        self.menu = Menu(self.canvas)
        self.running = True
        self.viewport_rect = pygame.Rect(0, 0, *self.logical_size)

    @staticmethod
    def _get_display_size() -> tuple[int, int]:
        info = pygame.display.Info()
        width = info.current_w or LOGICAL_WIDTH
        height = info.current_h or LOGICAL_HEIGHT
        return width, height

    def run(self):
        try:
            while self.running:
                dt = min(self.clock.tick(60) / 1000.0, 0.05)
                events = pygame.event.get()

                for event in events:
                    if event.type == pygame.QUIT:
                        self.running = False

                if self.running:
                    self.update(events, dt)
                    self.draw()
                    self._present()
        finally:
            pygame.quit()

    def update(self, events, dt: float):
        if self.state == "menu":
            action = self.menu.run(events, dt)

            if action == "start":
                self._start_level("solo")
            elif action == "duo":
                self._start_level("duo")
            elif action == "quit":
                self.running = False
            elif action in ("scores", "credits"):
                print(f"Opção selecionada: {action}")

        elif self.state == "playing" and self.level is not None:
            logical_events = self._convert_mouse_events(events)
            self.level.mouse_position = self._to_logical_position(
                pygame.mouse.get_pos()
            )
            action = self.level.handle_events(logical_events)

            if action == "menu":
                self.level = None
                self.state = "menu"
                return
            if action == "restart":
                self._start_level(self.level.mode)
                return

            self.level.update(dt)

    def _start_level(self, mode: str) -> None:
        self.level = Level1(self.canvas, mode=mode)
        self.state = "playing"

    def draw(self):
        if self.state == "menu":
            self.menu.draw()
        elif self.state == "playing" and self.level is not None:
            self.level.draw()
        else:
            self.canvas.fill((18, 10, 35))

    def _to_logical_position(self, position: tuple[int, int]) -> tuple[int, int]:
        scale_x = LOGICAL_WIDTH / self.viewport_rect.width
        scale_y = LOGICAL_HEIGHT / self.viewport_rect.height
        return (
            round((position[0] - self.viewport_rect.left) * scale_x),
            round((position[1] - self.viewport_rect.top) * scale_y),
        )

    def _convert_mouse_events(self, events):
        converted = []
        for event in events:
            if event.type in (pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP, pygame.MOUSEMOTION):
                data = dict(event.dict)
                data["pos"] = self._to_logical_position(event.pos)
                converted.append(pygame.event.Event(event.type, data))
            else:
                converted.append(event)
        return converted

    def _present(self) -> None:
        window_width, window_height = self.window.get_size()
        scale = min(
            window_width / LOGICAL_WIDTH,
            window_height / LOGICAL_HEIGHT,
        )

        scaled_size = (
            max(1, round(LOGICAL_WIDTH * scale)),
            max(1, round(LOGICAL_HEIGHT * scale)),
        )
        frame = pygame.transform.smoothscale(self.canvas, scaled_size)

        self.window.fill((0, 0, 0))
        self.viewport_rect = frame.get_rect(
            center=(window_width // 2, window_height // 2)
        )
        self.window.blit(frame, self.viewport_rect)
        pygame.display.flip()
