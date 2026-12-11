import pygame

pygame.init()

janela = pygame.display.set_mode((800, 600))
pygame.display.set_caption("Meu Primeiro Jogo")

executando = True

while executando:
    for evento in pygame.event.get():
        if evento.type == pygame.QUIT:
            executando = False

    janela.fill((30, 30, 50))
    pygame.display.flip()

pygame.quit()
