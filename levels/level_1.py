from pathlib import Path
import math
import random

import pygame

from ui.hud import GameHUD


LOGICAL_WIDTH = 1280
LOGICAL_HEIGHT = 720
WIN_SCORE = 25000


def load_animation(folder: Path, prefix: str, height: int) -> list[pygame.Surface]:
    if not folder.is_dir():
        return []
    paths = sorted(folder.glob(f"{prefix}*.png"))
    frames = []
    for path in paths:
        image = pygame.image.load(str(path)).convert_alpha()
        scale = height / max(1, image.get_height())
        size = (max(1, round(image.get_width() * scale)), height)
        frames.append(pygame.transform.smoothscale(image, size))
    return frames


class AnimatedPlayer:
    """Jogador com voo, movimento, parada, retorno, dano e morte."""

    def __init__(self, asset_root, player_folder, position, controls,
                 shoot_key, player_index, audio_manager=None):
        self.asset_path = asset_root / player_folder
        self.controls = controls
        self.shoot_key = shoot_key
        self.player_index = player_index
        self.audio = audio_manager
        self.lives = 3
        self.speed = 285.0
        self.position = pygame.Vector2(position)
        self.facing_right = True
        self.frame_index = 0
        self.animation_timer = 0.0
        self.state = "idle"
        self.state_timer = 0.0
        self.invulnerable_timer = 0.0
        self.shoot_cooldown = 0.0
        self.alive = True
        self.was_moving = False
        self.death_animation_done = False

        if player_index == 0:
            folders = {
                "idle": ("idle_flight", "idle_flight_"),
                "move": ("movement", "movement_"),
                "stop": ("stopping", "stopping_"),
                "turn": ("turning", "turning_"),
                "damage": ("damage", "damage_"),
                "death": ("death", "death_"),
            }
        else:
            folders = {
                "idle": ("idle_flight", "frame_"),
                "move": ("dash", "frame_"),
                "stop": ("stopping", "frame_"),
                "turn": ("turning", "frame_"),
                "damage": ("damage", "frame_"),
                "death": ("death", "frame_"),
            }

        self.animations = {
            key: load_animation(self.asset_path / folder, prefix, 112)
            for key, (folder, prefix) in folders.items()
        }
        for key in ("idle", "move", "stop", "turn", "damage", "death"):
            if not self.animations[key]:
                raise FileNotFoundError(
                    f"Animação '{key}' não encontrada em {self.asset_path}"
                )

        self.image = self.animations["idle"][0]
        self.rect = self.image.get_rect(center=(round(self.position.x), round(self.position.y)))
        self.hitbox = pygame.Rect(0, 0, 1, 1)
        self._update_hitbox()

    def _set_state(self, state):
        if state != self.state:
            self.state = state
            self.frame_index = 0
            self.animation_timer = 0.0
            self.state_timer = 0.0

    def _update_hitbox(self):
        self.hitbox.size = (max(22, int(self.rect.width * .48)),
                            max(20, int(self.rect.height * .42)))
        self.hitbox.center = (self.rect.centerx,
                              self.rect.centery + int(self.rect.height * .10))

    def update(self, dt, bounds):
        self.invulnerable_timer = max(0.0, self.invulnerable_timer - dt)
        self.shoot_cooldown = max(0.0, self.shoot_cooldown - dt)

        if not self.alive or self.state == "death":
            self._animate(dt, loop=False)
            return

        if self.state == "damage":
            self._animate(dt, loop=False)
            if self.state_timer >= .55:
                self._set_state("idle")
            return

        keys = pygame.key.get_pressed()
        direction = pygame.Vector2(
            int(bool(keys[self.controls["right"]])) - int(bool(keys[self.controls["left"]])),
            int(bool(keys[self.controls["down"]])) - int(bool(keys[self.controls["up"]])),
        )
        moving = direction.length_squared() > 0
        old_facing = self.facing_right

        if moving:
            direction = direction.normalize()
            self.position += direction * self.speed * dt
            if direction.x:
                self.facing_right = direction.x > 0
            # A animação turning toca quando a direção horizontal é invertida.
            if direction.x and old_facing != self.facing_right:
                self._set_state("turn")
            elif self.state == "turn" and self.frame_index < len(self.animations["turn"]) - 1:
                pass
            else:
                self._set_state("move")
        else:
            if self.was_moving:
                self._set_state("stop")
            elif self.state == "stop" and self.frame_index < len(self.animations["stop"]) - 1:
                pass
            else:
                self._set_state("idle")

        half_w, half_h = self.rect.width / 2, self.rect.height / 2
        self.position.x = max(bounds.left + half_w, min(bounds.right - half_w, self.position.x))
        self.position.y = max(bounds.top + half_h, min(bounds.bottom - half_h, self.position.y))
        self.was_moving = moving
        self._animate(dt, loop=self.state in ("idle", "move"))

    def _animate(self, dt, loop=True):
        frames = self.animations[self.state]
        self.state_timer += dt
        self.animation_timer += dt
        interval = .10 if self.state in ("damage", "death") else .12
        while self.animation_timer >= interval:
            self.animation_timer -= interval
            if self.frame_index < len(frames) - 1:
                self.frame_index += 1
            elif loop:
                self.frame_index = 0
        if self.state == "death" and self.frame_index == len(frames) - 1 and self.state_timer >= len(frames) * interval:
            self.death_animation_done = True
        self.image = frames[min(self.frame_index, len(frames) - 1)]
        if not self.facing_right:
            self.image = pygame.transform.flip(self.image, True, False)
        self.rect = self.image.get_rect(center=(round(self.position.x), round(self.position.y)))
        self._update_hitbox()

    def take_damage(self):
        if not self.alive or self.invulnerable_timer > 0:
            return False
        self.lives = max(0, self.lives - 1)
        self.invulnerable_timer = 1.25
        if self.lives == 0:
            self.alive = False
            self._set_state("death")
            sound = "morte"
        else:
            self._set_state("damage")
            sound = "dano"
        if self.audio:
            self.audio.play_effect(f"player{self.player_index + 1}.{sound}")
        return True

    def can_shoot(self):
        if not self.alive or self.state in ("damage", "death"):
            return False
        if self.shoot_cooldown > 0:
            return False
        keys = pygame.key.get_pressed()
        if keys[self.shoot_key]:
            self.shoot_cooldown = .32
            if self.audio:
                self.audio.play_effect(f"player{self.player_index + 1}.disparo")
            return True
        return False

    def draw(self, surface):
        if self.invulnerable_timer > 0 and self.state != "damage":
            if int(self.invulnerable_timer * 12) % 2 == 0:
                return
        surface.blit(self.image, self.rect)


class Projectile:
    """Projétil animado: voo com quatro quadros e impacto com dois quadros."""

    def __init__(self, flight_frames, impact_frames, position, velocity, audio=None, player_index=0):
        self.flight_frames = flight_frames
        self.impact_frames = impact_frames
        self.frames = flight_frames
        self.frame_index = 0
        self.frame_timer = 0.0
        self.image = self.frames[0]
        self.position = pygame.Vector2(position)
        self.velocity = velocity
        self.rect = self.image.get_rect(center=position)
        self.alive = True
        self.impacting = False
        self.audio = audio
        self.player_index = player_index

    def impact(self):
        if self.impacting or not self.alive:
            return
        self.impacting = True
        self.frames = self.impact_frames or self.flight_frames
        self.frame_index = 0
        self.frame_timer = 0.0
        if self.audio:
            self.audio.play_effect(f"player{self.player_index + 1}.impacto")

    def update(self, dt):
        self.frame_timer += dt
        if self.frame_timer >= .075:
            self.frame_timer %= .075
            if self.frame_index < len(self.frames) - 1:
                self.frame_index += 1
            elif self.impacting:
                self.alive = False
            else:
                self.frame_index = 0
        if not self.impacting:
            self.position.y += self.velocity * dt
            if self.rect.bottom < 0 or self.rect.top > LOGICAL_HEIGHT:
                self.alive = False
        self.image = self.frames[min(self.frame_index, len(self.frames) - 1)]
        self.rect = self.image.get_rect(center=(round(self.position.x), round(self.position.y)))

    def draw(self, surface):
        surface.blit(self.image, self.rect)


class Cicada:
    """Inimigo que cruza a tela da direita para a esquerda em trajetória ondulada."""

    def __init__(self, asset_path, x, y, speed, audio=None, target_height=82):
        self.animations = {
            "fly": load_animation(asset_path / "fly", "fly_", target_height),
            "damage": load_animation(asset_path / "damage", "damage_", target_height),
            "death": load_animation(asset_path / "death", "death_", target_height),
        }
        if not all(self.animations.values()):
            raise FileNotFoundError(f"Animações incompletas para inimigo: {asset_path}")
        self.audio = audio
        self.state = "fly"
        self.frame_index = 0
        self.frame_timer = 0.0
        self.state_timer = 0.0
        self.position = pygame.Vector2(x, y)
        self.speed = float(speed)
        self.base_y = float(y)
        self.wave_amplitude = random.uniform(24.0, 76.0)
        self.wave_frequency = random.uniform(0.85, 1.65)
        self.wave_phase = random.uniform(0.0, math.tau)
        self.age = 0.0
        self.image = self.animations["fly"][0]
        self.rect = self.image.get_rect(center=(x, y))
        self.hitbox = self.rect.inflate(-int(self.rect.width * .35),
                                        -int(self.rect.height * .35))
        self.alive = True

    def _set_state(self, state):
        self.state = state
        self.frame_index = 0
        self.frame_timer = 0.0
        self.state_timer = 0.0

    def hit(self):
        if self.state != "fly":
            return False
        self._set_state("damage")
        return True

    def force_death(self):
        if self.state != "death":
            self._set_state("death")

    def update(self, dt):
        self.state_timer += dt
        self.frame_timer += dt

        if self.state == "fly":
            self.age += dt
            self.position.x -= self.speed * dt
            wave_y = self.base_y + math.sin(
                self.age * self.wave_frequency + self.wave_phase
            ) * self.wave_amplitude
            self.position.y = max(150.0, min(LOGICAL_HEIGHT - 50.0, wave_y))
        elif self.state == "damage" and self.state_timer >= .18:
            self._set_state("death")
            if self.audio:
                self.audio.play_effect("cigarra.morte")

        frames = self.animations[self.state]
        interval = .10
        while self.frame_timer >= interval:
            self.frame_timer -= interval
            if self.frame_index < len(frames) - 1:
                self.frame_index += 1
            elif self.state == "fly":
                self.frame_index = 0
            elif self.state == "death":
                self.alive = False
                break

        self.image = frames[min(self.frame_index, len(frames) - 1)]
        self.rect = self.image.get_rect(center=(round(self.position.x), round(self.position.y)))
        self.hitbox = self.rect.inflate(-int(self.rect.width * .35),
                                        -int(self.rect.height * .35))

    def draw(self, surface):
        surface.blit(self.image, self.rect)


class GameOverScreen:
    """Tela final com arte original, pontuação e botões clicáveis."""

    DIGIT_NAMES = {
        "0": "numero_zero", "1": "numero_um", "2": "numero_dois",
        "3": "numero_tres", "4": "numero_quatro", "5": "numero_cinco",
        "6": "numero_seis", "7": "numero_sete", "8": "numero_oito",
        "9": "numero_nove",
    }

    def __init__(self, screen, game_over_root):
        self.screen = screen
        self.root = game_over_root
        self.background = self._load("background/fundo_game_over.png", (760, 448))
        self.panel = self._load("ui/painel_game_over.png", (490, 512))
        self.score_panel = self._load("ui/painel_pontuacao_final.png", (340, 111))
        self.retry = self._load("botoes/botao_tentar_novamente.png", (370, 63))
        self.menu = self._load("botoes/botao_menu_principal.png", (372, 71))
        numbers = self.root / "numeros"
        self.digits = {}
        for char, filename in self.DIGIT_NAMES.items():
            path = numbers / f"{filename}.png"
            if not path.is_file():
                raise FileNotFoundError(f"Número da tela final não encontrado: {path}")
            image = pygame.image.load(str(path)).convert_alpha()
            # Mantém uma pequena margem transparente para não cortar contornos
            # e usa a altura real do PNG já recortado.
            target_height = 46
            scale = target_height / max(1, image.get_height())
            size = (max(1, round(image.get_width() * scale)), target_height)
            self.digits[char] = pygame.transform.smoothscale(image, size)

        self.background_rect = self.background.get_rect(topleft=(14, 72))
        self.panel_rect = self.panel.get_rect(topright=(1268, 12))
        self.retry_rect = self.retry.get_rect(topleft=(20, 555))
        self.menu_rect = self.menu.get_rect(topleft=(20, 634))
        self.score_rect = self.score_panel.get_rect(topleft=(405, 563))
        self.font = pygame.font.Font(None, 50)
        self.small_font = pygame.font.Font(None, 26)

    def _load(self, relative, size):
        path = self.root / relative
        if not path.is_file():
            raise FileNotFoundError(f"Asset da tela final não encontrado: {path}")
        image = pygame.image.load(str(path)).convert_alpha()
        return pygame.transform.smoothscale(image, size)

    def handle_event(self, event):
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.retry_rect.collidepoint(event.pos):
                return "restart"
            if self.menu_rect.collidepoint(event.pos):
                return "menu"
        return None

    def draw(self, score, victory=False, mouse_position=(0, 0)):
        self.screen.fill((20, 7, 45))
        self.screen.blit(self.background, self.background_rect)
        self.screen.blit(self.panel, self.panel_rect)

        if victory:
            # A arte fornecida traz "GAME OVER"; cobrimos apenas o letreiro central
            # para apresentar VITÓRIA sem deformar os ornamentos da moldura.
            title_cover = pygame.Rect(self.panel_rect.x + 88, self.panel_rect.y + 78, 314, 150)
            pygame.draw.rect(self.screen, (52, 0, 79), title_cover, border_radius=22)
            title = self.font.render("VITÓRIA!", True, (255, 218, 105))
            self.screen.blit(title, title.get_rect(center=title_cover.center))

        self.screen.blit(self.retry, self.retry_rect)
        self.screen.blit(self.menu, self.menu_rect)
        self.screen.blit(self.score_panel, self.score_rect)

        text = str(max(0, min(WIN_SCORE, int(score))))
        gap = 3
        widths = [self.digits[char].get_width() for char in text]
        total = sum(widths) + gap * (len(text) - 1)
        start_x = self.score_rect.centerx - total // 2
        x = start_x
        for char in text:
            digit = self.digits[char]
            y = self.score_rect.centery - digit.get_height() // 2
            self.screen.blit(digit, (x, y))
            x += digit.get_width() + gap

        if self.retry_rect.collidepoint(mouse_position):
            pygame.draw.rect(self.screen, (255, 225, 130), self.retry_rect, 2, border_radius=18)
        if self.menu_rect.collidepoint(mouse_position):
            pygame.draw.rect(self.screen, (255, 225, 130), self.menu_rect, 2, border_radius=18)


class Level1:
    """Fase solo/duo, combate, áudio, meta de 25 mil e telas finais."""

    def __init__(self, screen, mode="solo", audio_manager=None):
        if mode not in {"solo", "duo"}:
            raise ValueError("O modo deve ser 'solo' ou 'duo'.")
        self.screen = screen
        self.width, self.height = screen.get_size()
        self.mode = mode
        self.audio = audio_manager
        self.mouse_position = (0, 0)
        self.project_root = Path(__file__).resolve().parents[1]
        images_root = self.project_root / "assets" / "imagens"
        self.character_root = images_root / "characters"
        self.level_assets = images_root / "level" / "Assets_Cenario_Gato_Arcano"
        self.ui_assets = images_root / "controls_and_ui"
        self.game_over_root = images_root / "game_over"

        self.background = self._load_background(images_root / "menu" / "background fase.png")
        self.clouds = self._create_scrolling("nuvens", [
            (120, 105, 13, 220, 110), (520, 205, 18, 250, 125),
            (930, 95, 15, 230, 115), (1380, 290, 20, 260, 130),
            (1780, 150, 12, 220, 110)])
        self.islands = self._create_scrolling("ilhas", [
            (260, 455, 12, 175, 175), (850, 525, 16, 185, 185),
            (1450, 420, 10, 165, 165)])

        self.players = self._create_players()
        self.hud = GameHUD(self.screen, self.ui_assets, self.mode, self.audio)
        self.score = 0
        self.elapsed = 0.0
        self.spawn_timer = 1.5
        self.enemies = []
        self.projectiles = []
        self.collectible = None
        self.collectible_spawn_timer = random.uniform(8, 13)
        self.pickup_image = self._load_scaled(
            self.ui_assets / "Assets_UI_Controles_Gato_Arcano" / "icones" / "patinha.png",
            (38, 34))
        self.projectile_frames, self.impact_frames = self._load_projectile_animations()
        self.enemy_asset_path = self.character_root / "assets enemy"
        self.font = pygame.font.Font(None, 42)
        self.end_state = None
        self.victory_pending = False
        self.end_screen = GameOverScreen(self.screen, self.game_over_root)
        self.enemy_base_score = 250
        self.audio_end_started = False
        if self.audio:
            self.audio.play_ambient_loop(True)

    def _load_background(self, path):
        if not path.is_file():
            raise FileNotFoundError(f"Background não encontrado: {path}")
        image = pygame.image.load(str(path)).convert()
        scale = max(self.width / image.get_width(), self.height / image.get_height())
        size = (round(image.get_width() * scale), round(image.get_height() * scale))
        image = pygame.transform.smoothscale(image, size)
        x = (size[0] - self.width) // 2
        y = (size[1] - self.height) // 2
        return image.subsurface(pygame.Rect(x, y, self.width, self.height)).copy()

    def _load_scaled(self, path, size):
        if not path.is_file():
            raise FileNotFoundError(f"Asset não encontrado: {path}")
        return pygame.transform.smoothscale(pygame.image.load(str(path)).convert_alpha(), size)

    def _create_scrolling(self, folder, placements):
        directory = self.level_assets / folder
        paths = sorted(directory.glob("*.png"))
        if not paths:
            raise FileNotFoundError(f"Assets ausentes: {directory}")
        sprites = []
        for index, (x, y, speed, max_w, max_h) in enumerate(placements):
            image = pygame.image.load(str(paths[index % len(paths)])).convert_alpha()
            factor = min(max_w / image.get_width(), max_h / image.get_height(), 1)
            image = pygame.transform.smoothscale(
                image, (max(1, round(image.get_width() * factor)),
                        max(1, round(image.get_height() * factor))))
            sprites.append({"image": image, "x": float(x), "y": y,
                            "speed": speed, "rect": image.get_rect(topleft=(x, y))})
        return sprites

    def _create_players(self):
        root = self.character_root
        players = [AnimatedPlayer(
            root, "assets player 1", (self.width * .27, self.height * .55),
            {"left": pygame.K_LEFT, "right": pygame.K_RIGHT,
             "up": pygame.K_UP, "down": pygame.K_DOWN},
            pygame.K_SPACE, 0, self.audio)]
        if self.mode == "duo":
            players.append(AnimatedPlayer(
                root, "assets player 2", (self.width * .42, self.height * .70),
                {"left": pygame.K_a, "right": pygame.K_d,
                 "up": pygame.K_w, "down": pygame.K_s},
                pygame.K_f, 1, self.audio))
        return players

    def _load_projectile_animations(self):
        base = self.character_root / "Assets_Projeteis_Players"
        flight, impact = [], []
        for folder in ("player_1_dourado", "player_2_azul"):
            path = base / folder
            flight_frames = [
                self._load_scaled(path / filename, (34, 42))
                for filename in ("01_orbe_magico.png", "02_orbe_magico_alternativo.png",
                                 "03_projetil_estrela.png", "04_disparo_energia.png")
            ]
            impact_frames = [
                self._load_scaled(path / filename, (44, 44))
                for filename in ("05_explosao_impacto.png", "06_fragmentos_magicos.png")
            ]
            flight.append(flight_frames)
            impact.append(impact_frames)
        return flight, impact

    def handle_events(self, events):
        for event in events:
            if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                if self.audio:
                    self.audio.play_effect("interface.voltar")
                return "menu"
            if event.type == pygame.KEYDOWN and event.key == pygame.K_p and self.end_state is None:
                self.hud.paused = not self.hud.paused
                if self.audio:
                    self.audio.play_effect("interface.alternar")
            if self.end_state is not None:
                action = self.end_screen.handle_event(event)
                if action:
                    if self.audio:
                        self.audio.play_effect("interface.confirmar")
                    return action
            else:
                action = self.hud.handle_event(event)
                if action in ("menu", "restart"):
                    if self.audio:
                        self.audio.play_effect("interface.confirmar")
                    return action
                if action in ("pause", "resume", "volume") and self.audio:
                    self.audio.play_effect("interface.alternar")
        return None

    def stop_audio(self):
        if self.audio:
            self.audio.play_cicada_flight(False)
            self.audio.play_ambient_loop(False)

    def _update_scrolling(self, sprites, dt):
        for item in sprites:
            item["x"] -= item["speed"] * dt
            if item["x"] + item["rect"].width < 0:
                item["x"] = self.width + item["rect"].width
            item["rect"].topleft = (round(item["x"]), item["y"])

    def _difficulty(self):
        return max(.48, 1.65 - self.elapsed * .012), min(255.0, 105.0 + self.elapsed * 2.0)

    def _start_victory_sequence(self):
        if self.victory_pending or self.end_state:
            return
        self.victory_pending = True
        self.score = WIN_SCORE
        self.collectible = None
        self.projectiles.clear()
        self.spawn_timer = 999999
        if self.audio:
            self.audio.play_cicada_flight(False)
            self.audio.play_music("climax", force=True)
            self.audio.play_effect("pontuacao.bonus")
            self.audio.play_effect("cigarra.morte")
        for enemy in self.enemies:
            enemy.force_death()
        if not self.enemies:
            self._finish("victory")

    def _finish(self, state):
        if self.end_state:
            return
        self.end_state = state
        self.hud.paused = False
        if self.audio:
            self.audio.play_cicada_flight(False)
            self.audio.play_ambient_loop(False)
            if state == "defeat":
                self.audio.stop_music()
                self.audio.play_effect("interface.erro")
            else:
                self.audio.play_music("final", loops=0, force=True)

    def update(self, dt):
        if self.hud.paused or self.end_state is not None:
            return

        self.elapsed += dt
        if self.audio and self.elapsed >= 60 and not self.victory_pending:
            self.audio.play_music("intensa")
        self._update_scrolling(self.clouds, dt)
        self._update_scrolling(self.islands, dt)

        bounds = pygame.Rect(8, self.hud.playable_top, self.width - 16,
                             self.height - self.hud.playable_top - 10)
        for index, player in enumerate(self.players):
            player.update(dt, bounds)
            if player.can_shoot():
                start = (player.rect.centerx, player.rect.top + 12)
                self.projectiles.append(Projectile(
                    self.projectile_frames[index], self.impact_frames[index],
                    start, -560, self.audio, index))

        living_players = [player for player in self.players if player.alive]

        if not self.victory_pending:
            spawn_interval, enemy_speed = self._difficulty()
            self.spawn_timer -= dt
            if self.spawn_timer <= 0 and living_players:
                x = self.width + random.randint(45, 110)
                y = random.randint(
                    self.hud.playable_top + 55,
                    self.height - 85,
                )
                self.enemies.append(Cicada(
                    self.enemy_asset_path, x, y, enemy_speed, self.audio))
                self.spawn_timer = spawn_interval

        for enemy in self.enemies:
            enemy.update(dt)
            if enemy.state == "fly" and not self.victory_pending:
                for player in living_players:
                    if enemy.hitbox.colliderect(player.hitbox):
                        if player.take_damage():
                            enemy.hit()
                            if self.audio:
                                self.audio.play_effect("cigarra.dano")
                        break
            if enemy.state == "fly" and enemy.rect.right < 0:
                enemy.alive = False

        for projectile in self.projectiles:
            projectile.update(dt)
            if not projectile.alive or projectile.impacting:
                continue
            for enemy in self.enemies:
                if enemy.state == "fly" and projectile.rect.colliderect(enemy.hitbox):
                    projectile.impact()
                    if enemy.hit():
                        self.score = min(WIN_SCORE, self.score + self.enemy_base_score)
                        if self.audio:
                            self.audio.play_effect("cigarra.dano")
                            self.audio.play_effect("pontuacao.pontos")
                    break

        self.enemies = [enemy for enemy in self.enemies if enemy.alive]
        self.projectiles = [shot for shot in self.projectiles if shot.alive]

        if self.audio:
            self.audio.play_cicada_flight(any(e.state == "fly" for e in self.enemies))

        if not self.victory_pending:
            self._update_collectible(dt)
            if self.score >= WIN_SCORE:
                self._start_victory_sequence()

        if self.victory_pending and not self.enemies:
            self._finish("victory")
        elif (not self.victory_pending
              and all(not player.alive for player in self.players)
              and all(player.death_animation_done for player in self.players)):
            self._finish("defeat")

    def _update_collectible(self, dt):
        if self.collectible is None:
            self.collectible_spawn_timer -= dt
            if self.collectible_spawn_timer <= 0:
                x = random.randint(70, self.width - 70)
                y = random.randint(self.hud.playable_top + 35, self.height - 80)
                self.collectible = {
                    "x": x, "y": y, "age": 0.0,
                    "rect": self.pickup_image.get_rect(center=(x, y))}
            return
        item = self.collectible
        item["age"] += dt
        item["rect"].center = (item["x"], round(item["y"] + math.sin(item["age"] * 4) * 6))
        if item["age"] >= 12:
            self.collectible = None
            self.collectible_spawn_timer = random.uniform(8, 14)
            return
        for index, player in enumerate(self.players):
            if player.alive and player.hitbox.colliderect(item["rect"]):
                self._collect_extra_life(index)
                self.collectible = None
                self.collectible_spawn_timer = random.uniform(8, 14)
                break

    def _collect_extra_life(self, collector_index):
        collector = self.players[collector_index]
        if collector.lives < 3:
            collector.lives += 1
            if self.audio:
                self.audio.play_effect("pontuacao.bonus")
            return
        if self.mode == "duo":
            partner = self.players[1 - collector_index]
            # Um jogador morto não recebe vida extra: a patinha não o revive.
            if partner.alive and partner.lives < 3:
                partner.lives += 1
                if self.audio:
                    self.audio.play_effect("pontuacao.bonus")
                return
        # Se o coletor já está com 3 vidas e o parceiro está morto/cheio,
        # converte a patinha diretamente em pontos.
        self.score = min(WIN_SCORE, self.score + 100)
        if self.audio:
            self.audio.play_effect("pontuacao.pontos")

    def draw(self):
        if self.end_state is not None:
            self.end_screen.draw(self.score, self.end_state == "victory", self.mouse_position)
            return

        self.screen.blit(self.background, (0, 0))
        for group in (self.clouds, self.islands):
            for item in group:
                self.screen.blit(item["image"], item["rect"])
        if self.collectible is not None:
            self.screen.blit(self.pickup_image, self.collectible["rect"])
        for enemy in self.enemies:
            enemy.draw(self.screen)
        for projectile in self.projectiles:
            projectile.draw(self.screen)
        for player in self.players:
            player.draw(self.screen)

        self.hud.update_hover(self.mouse_position)
        self.hud.draw(self.score, self.players)

        bar_width = 260
        bar_y = max(self.hud.score_rect.bottom + 10, 98)
        bar_rect = pygame.Rect((self.width - bar_width) // 2, bar_y, bar_width, 9)
        pygame.draw.rect(self.screen, (35, 22, 57), bar_rect, border_radius=5)
        fill = bar_rect.copy()
        fill.width = round(bar_width * min(1.0, self.score / WIN_SCORE))
        pygame.draw.rect(self.screen, (246, 190, 74), fill, border_radius=5)
