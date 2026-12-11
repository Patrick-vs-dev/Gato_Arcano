import pygame
from entities.entity import Entity


class Player(Entity):

    def __init__(self, image, position):
        super().__init__("Player", image, position)
        self.speed = 5

    def draw(self, window):
        window.blit(self.image, self.rect)

    def move(self):
        keys = pygame.key.get_pressed()

        if keys[pygame.K_LEFT]:
            self.rect.x -= self.speed

        if keys[pygame.K_RIGHT]:
            self.rect.x += self.speed

        if keys[pygame.K_UP]:
            self.rect.y -= self.speed

        if keys[pygame.K_DOWN]:
            self.rect.y += self.speed

    def shoot(self):
        pass

    def take_damage(self):
        pass
