
import pygame
from menu import Menu


class Game:

    def __init__(self):

        pygame.init()

        # Configuração da janela
        self.width = 1280
        self.height = 720

        self.window = pygame.display.set_mode(
            (self.width, self.height)
        )

        pygame.display.set_caption("Gato Arcano")

        self.clock = pygame.time.Clock()

        # Dados do jogo
        self.score = 0
        self.lives = 3
        self.state = "menu"

        # Inicialização do menu
        self.menu = Menu(self.window)

        self.running = True

    def run(self):

        while self.running:

            # Tempo entre os quadros
            dt = self.clock.tick(60) / 1000

            events = pygame.event.get()

            for event in events:

                if event.type == pygame.QUIT:
                    self.running = False

            self.update(events, dt)
            self.draw()

            pygame.display.flip()

        pygame.quit()

    def update(self, events, dt):

        if self.state == "menu":

            action = self.menu.run(events, dt)

            if action == "start":
                self.state = "playing"

            elif action == "quit":
                self.running = False

            elif action in ("duo", "scores", "credits"):
                print(f"Opção selecionada: {action}")

        elif self.state == "playing":

            for event in events:

                if event.type == pygame.KEYDOWN:

                    if event.key == pygame.K_ESCAPE:
                        self.state = "menu"

            self.check_victory()
            self.check_game_over()

    def draw(self):

        if self.state == "menu":

            self.menu.draw()

        elif self.state == "playing":

            self.window.fill((30, 20, 55))

            font = pygame.font.Font(None, 48)

            text = font.render(
                "FASE EM DESENVOLVIMENTO",
                True,
                (255, 255, 255)
            )

            self.window.blit(
                text,
                text.get_rect(
                    center=(self.width // 2, self.height // 2)
                )
            )

    def check_victory(self):
        return False

    def check_game_over(self):
        return self.lives <= 0
