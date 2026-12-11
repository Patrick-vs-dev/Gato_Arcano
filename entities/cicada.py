
from entities.entity import Entity


class Cicada(Entity):

    def __init__(self, image, position):
        super().__init__("Cicada", image, position)
        self.speed = 2

    def draw(self, window):
        window.blit(self.image, self.rect)

    def move(self):
        self.rect.y += self.speed
