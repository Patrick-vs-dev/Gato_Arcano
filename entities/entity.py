
from abc import ABC, abstractmethod
import pygame


class Entity(ABC):

    def __init__(self, name, image, position):
        self.name = name
        self.image = image
        self.rect = self.image.get_rect(topleft=position)

    @abstractmethod
    def draw(self, window):
        pass

    @abstractmethod
    def move(self):
        pass
