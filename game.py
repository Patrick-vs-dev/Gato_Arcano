from pathlib import Path
import pygame

from levels.level_1 import LOGICAL_HEIGHT, LOGICAL_WIDTH, Level1
from menu import Menu
from systems.audio_manager import AudioManager
from systems.score_manager import ScoreManager


class Game:
    """Controla janela, escala lógica, áudio e estados principais do jogo."""

    def __init__(self):
        pygame.init()
        try:
            pygame.mixer.init()
        except pygame.error:
            # O jogo continua funcionando mesmo se o dispositivo de áudio falhar.
            pass

        self.project_root = Path(__file__).resolve().parent
        self.audio = AudioManager(self.project_root)
        self.score_manager = ScoreManager(self.project_root)
        self.logical_size = (LOGICAL_WIDTH, LOGICAL_HEIGHT)
        self.display_size = self._get_display_size()
        self.window = pygame.display.set_mode(self.display_size, pygame.FULLSCREEN)
        pygame.display.set_caption("Gato Arcano")
        self.canvas = pygame.Surface(self.logical_size).convert()
        self.clock = pygame.time.Clock()
        self.state = "menu"
        self.level = None
        self.saved_end_state = None
        self.menu = Menu(self.canvas, self.audio, self.score_manager)
        self.running = True
        self.viewport_rect = pygame.Rect(0, 0, *self.logical_size)
        self.audio.play_music("menu")

    @staticmethod
    def _get_display_size():
        info = pygame.display.Info()
        return info.current_w or LOGICAL_WIDTH, info.current_h or LOGICAL_HEIGHT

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
            self.audio.play_cicada_flight(False)
            pygame.quit()

    def update(self, events, dt):
        if self.state == "menu":
            action = self.menu.run(self._convert_mouse_events(events), dt)
            if action == "start":
                self._start_level("solo", self.menu.selected_character)
            elif action == "duo":
                self._start_level("duo")
            elif action == "quit":
                self.running = False

        elif self.state == "playing" and self.level is not None:
            logical_events = self._convert_mouse_events(events)
            self.level.mouse_position = self._to_logical_position(pygame.mouse.get_pos())
            action = self.level.handle_events(logical_events)
            if action == "menu":
                self.level.stop_audio()
                self.level = None
                self.state = "menu"
                self.audio.play_music("menu", force=True)
                return
            if action == "restart":
                mode = self.level.mode
                selected_character = self.level.selected_character
                self.level.stop_audio()
                self._start_level(mode, selected_character)
                return
            self.level.update(dt)
            if self.level.end_state is not None and self.saved_end_state is None:
                self.score_manager.add_score(self.level.score, self.level.mode)
                self.saved_end_state = self.level.end_state

    def _start_level(self, mode, selected_character="pink"):
        self.level = Level1(
            self.canvas, mode=mode, audio_manager=self.audio,
            selected_character=selected_character
        )
        self.saved_end_state = None
        self.state = "playing"
        self.audio.play_music("fase", force=True)

    def draw(self):
        if self.state == "menu":
            self.menu.draw(self._to_logical_position(pygame.mouse.get_pos()))
        elif self.state == "playing" and self.level is not None:
            self.level.draw()
        else:
            self.canvas.fill((18, 10, 35))

    def _to_logical_position(self, position):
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

    def _present(self):
        window_width, window_height = self.window.get_size()
        scale = min(window_width / LOGICAL_WIDTH, window_height / LOGICAL_HEIGHT)
        scaled_size = (max(1, round(LOGICAL_WIDTH * scale)),
                       max(1, round(LOGICAL_HEIGHT * scale)))
        frame = pygame.transform.smoothscale(self.canvas, scaled_size)
        self.window.fill((0, 0, 0))
        self.viewport_rect = frame.get_rect(center=(window_width // 2, window_height // 2))
        self.window.blit(frame, self.viewport_rect)
        pygame.display.flip()
