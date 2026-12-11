
from entities.entity import Entity


class Projectile(Entity):

    def __init__(self, image, position):
        super().__init__("Projectile", image, position)
        self.speed = 7

    def draw(self, window):
        window.blit(self.image, self.rect)

    def move(self):
        self.rect.y -= self.speed
