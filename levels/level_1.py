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
    """Jogador com estados de voo, movimento, parada, curva, dano e morte."""

    def __init__(self, asset_root, player_folder, position, controls,
                 shoot_key, player_index):
        self.asset_path = asset_root / player_folder
        self.controls = controls
        self.shoot_key = shoot_key
        self.player_index = player_index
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

    def _frames(self):
        return self.animations[self.state]

    def _set_state(self, state, reset=True):
        if state != self.state or reset:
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

        if not self.alive:
            self._animate(dt, loop=False)
            return

        keys = pygame.key.get_pressed()
        direction = pygame.Vector2(
            int(bool(keys[self.controls["right"]])) - int(bool(keys[self.controls["left"]])),
            int(bool(keys[self.controls["down"]])) - int(bool(keys[self.controls["up"]])),
        )
        moving = direction.length_squared() > 0

        if self.state in ("damage", "death"):
            self._animate(dt, loop=False)
            if self.state == "damage" and self.state_timer >= .55:
                self._set_state("idle")
            return

        if moving:
            direction = direction.normalize()
            old_facing = self.facing_right
            self.position += direction * self.speed * dt
            if direction.x != 0:
                self.facing_right = direction.x > 0

            if direction.x != 0 and old_facing != self.facing_right:
                self._set_state("turn")
            elif self.state == "turn" and self.frame_index < len(self._frames()) - 1:
                pass
            else:
                self._set_state("move")
        else:
            if self.was_moving and self.state != "stop":
                self._set_state("stop")
            elif self.state == "stop" and self.frame_index < len(self._frames()) - 1:
                pass
            else:
                self._set_state("idle")

        half_w, half_h = self.rect.width / 2, self.rect.height / 2
        self.position.x = max(bounds.left + half_w, min(bounds.right - half_w, self.position.x))
        self.position.y = max(bounds.top + half_h, min(bounds.bottom - half_h, self.position.y))
        self.was_moving = moving
        self._animate(dt, loop=self.state in ("idle", "move"))

    def _animate(self, dt, loop=True):
        frames = self._frames()
        self.state_timer += dt
        self.animation_timer += dt
        interval = .10 if self.state in ("damage", "death") else .12
        while self.animation_timer >= interval:
            self.animation_timer -= interval
            if self.frame_index < len(frames) - 1:
                self.frame_index += 1
            elif loop:
                self.frame_index = 0
        self.image = frames[self.frame_index]
        if not self.facing_right:
            self.image = pygame.transform.flip(self.image, True, False)
        self.rect = self.image.get_rect(
            center=(round(self.position.x), round(self.position.y))
        )
        self._update_hitbox()

    def take_damage(self):
        if not self.alive or self.invulnerable_timer > 0:
            return False
        self.lives = max(0, self.lives - 1)
        self.invulnerable_timer = 1.25
        if self.lives == 0:
            self.alive = False
            self._set_state("death")
        else:
            self._set_state("damage")
        return True

    def can_shoot(self):
        if not self.alive or self.state in ("damage", "death"):
            return False
        if self.shoot_cooldown > 0:
            return False
        keys = pygame.key.get_pressed()
        if keys[self.shoot_key]:
            self.shoot_cooldown = .32
            return True
        return False

    def draw(self, surface):
        # Pisca durante a invulnerabilidade, sem esconder a animação de dano.
        if self.invulnerable_timer > 0 and self.state != "damage":
            if int(self.invulnerable_timer * 12) % 2 == 0:
                return
        surface.blit(self.image, self.rect)


class Projectile:
    def __init__(self, image, position, velocity=-520):
        self.image = image
        self.position = pygame.Vector2(position)
        self.velocity = velocity
        self.rect = image.get_rect(center=position)
        self.alive = True

    def update(self, dt):
        self.position.y += self.velocity * dt
        self.rect.center = (round(self.position.x), round(self.position.y))
        if self.rect.bottom < 0 or self.rect.top > LOGICAL_HEIGHT:
            self.alive = False

    def draw(self, surface):
        surface.blit(self.image, self.rect)


class Cicada:
    """Cigarra com animações de voo, dano e morte."""

    def __init__(self, asset_path, x, y, speed, target_height=82):
        self.animations = {
            "fly": load_animation(asset_path / "fly", "fly_", target_height),
            "damage": load_animation(asset_path / "damage", "damage_", target_height),
            "death": load_animation(asset_path / "death", "death_", target_height),
        }
        if not all(self.animations.values()):
            raise FileNotFoundError(f"Animações incompletas para inimigo: {asset_path}")
        self.state = "fly"
        self.frames_index = 0
        self.frame_timer = 0.0
        self.state_timer = 0.0
        self.position = pygame.Vector2(x, y)
        self.speed = speed
        self.horizontal_speed = random.uniform(-35, 35)
        self.image = self.animations["fly"][0]
        self.rect = self.image.get_rect(center=(x, y))
        self.hitbox = self.rect.inflate(-int(self.rect.width * .35),
                                        -int(self.rect.height * .35))
        self.alive = True
        self.dead_animation_done = False

    def hit(self):
        if self.state != "fly":
            return False
        self.state = "damage"
        self.frames_index = 0
        self.frame_timer = 0.0
        self.state_timer = 0.0
        return True

    def update(self, dt):
        self.state_timer += dt
        self.frame_timer += dt
        frames = self.animations[self.state]
        interval = .10

        if self.state == "fly":
            self.position.y += self.speed * dt
            self.position.x += self.horizontal_speed * dt
            if self.position.x < 35 or self.position.x > LOGICAL_WIDTH - 35:
                self.horizontal_speed *= -1
        elif self.state == "damage" and self.state_timer >= .18:
            self.state = "death"
            self.frames_index = 0
            self.frame_timer = 0.0
            self.state_timer = 0.0
        elif self.state == "death" and self.frames_index == len(frames) - 1:
            if self.state_timer >= .12:
                self.alive = False

        if self.frame_timer >= interval:
            self.frame_timer %= interval
            if self.frames_index < len(frames) - 1:
                self.frames_index += 1
            elif self.state == "fly":
                self.frames_index = 0

        frames = self.animations[self.state]
        self.image = frames[min(self.frames_index, len(frames) - 1)]
        self.rect = self.image.get_rect(
            center=(round(self.position.x), round(self.position.y))
        )
        self.hitbox = self.rect.inflate(-int(self.rect.width * .35),
                                        -int(self.rect.height * .35))

    def draw(self, surface):
        surface.blit(self.image, self.rect)


class Level1:
    """Fase de combate solo/duo com dificuldade progressiva e condição de vitória."""

    def __init__(self, screen, mode="solo"):
        if mode not in {"solo", "duo"}:
            raise ValueError("O modo deve ser 'solo' ou 'duo'.")
        self.screen = screen
        self.width, self.height = screen.get_size()
        self.mode = mode
        self.mouse_position = (0, 0)
        project_root = Path(__file__).resolve().parents[1]
        self.menu_assets = project_root / "assets" / "imagens" / "menu"
        self.scenery_assets = self.menu_assets / "Assets_Cenario_Gato_Arcano"
        self.background = self._load_background(self.menu_assets / "background fase.png")
        self.clouds = self._create_scrolling("nuvens", [
            (120, 105, 13, 220, 110), (520, 205, 18, 250, 125),
            (930, 95, 15, 230, 115), (1380, 290, 20, 260, 130),
            (1780, 150, 12, 220, 110)])
        self.islands = self._create_scrolling("ilhas", [
            (260, 455, 12, 175, 175), (850, 525, 16, 185, 185),
            (1450, 420, 10, 165, 165)])

        self.players = self._create_players()
        self.hud = GameHUD(self.screen, self.menu_assets, self.mode)
        self.score = 0
        self.elapsed = 0.0
        self.spawn_timer = 1.5
        self.enemies = []
        self.projectiles = []
        self.collectible = None
        self.collectible_spawn_timer = random.uniform(8, 13)
        self.pickup_points = 100
        self.pickup_image = self._load_scaled(
            self.menu_assets / "Assets_UI_Controles_Gato_Arcano" / "icones" / "patinha.png",
            (38, 34))
        self.projectile_images = self._load_projectiles()
        self.enemy_asset_path = self.menu_assets / "assets enemy"
        self.font = pygame.font.Font(None, 42)
        self.end_state = None
        self.end_timer = 0.0
        self.enemy_base_score = 250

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
        return pygame.transform.smoothscale(
            pygame.image.load(str(path)).convert_alpha(), size)

    def _create_scrolling(self, folder, placements):
        directory = self.scenery_assets / folder
        paths = sorted(directory.glob("*.png"))
        if not paths:
            raise FileNotFoundError(f"Assets ausentes: {directory}")
        sprites = []
        for index, (x, y, speed, max_w, max_h) in enumerate(placements):
            image = pygame.image.load(str(paths[index % len(paths)])).convert_alpha()
            factor = min(max_w / image.get_width(), max_h / image.get_height(), 1)
            image = pygame.transform.smoothscale(
                image, (round(image.get_width() * factor),
                        round(image.get_height() * factor)))
            sprites.append({"image": image, "x": float(x), "y": y,
                            "speed": speed, "rect": image.get_rect(topleft=(x, y))})
        return sprites

    def _create_players(self):
        root = self.menu_assets
        p1 = AnimatedPlayer(
            root, "assets player 1", (self.width * .27, self.height * .55),
            {"left": pygame.K_LEFT, "right": pygame.K_RIGHT,
             "up": pygame.K_UP, "down": pygame.K_DOWN},
            pygame.K_SPACE, 0)
        players = [p1]
        if self.mode == "duo":
            p2 = AnimatedPlayer(
                root, "assets player 2", (self.width * .42, self.height * .70),
                {"left": pygame.K_a, "right": pygame.K_d,
                 "up": pygame.K_w, "down": pygame.K_s},
                pygame.K_f, 1)
            players.append(p2)
        return players

    def _load_projectiles(self):
        base = self.menu_assets / "Assets_Projeteis_Players"
        result = []
        for folder in ("player_1_dourado", "player_2_azul"):
            image = self._load_scaled(base / folder / "01_orbe_magico.png", (34, 42))
            result.append(image)
        return result

    def handle_events(self, events):
        for event in events:
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    return "menu"
                if event.key == pygame.K_p and self.end_state is None:
                    self.hud.paused = not self.hud.paused
            action = self.hud.handle_event(event)
            if action in ("menu", "restart"):
                return action
        return None

    def _update_scrolling(self, sprites, dt):
        for item in sprites:
            item["x"] -= item["speed"] * dt
            if item["x"] + item["rect"].width < 0:
                item["x"] = self.width + item["rect"].width
            item["rect"].topleft = (round(item["x"]), item["y"])

    def _difficulty(self):
        # A cada 20 segundos reduz o intervalo, até um mínimo seguro.
        spawn_interval = max(.48, 1.65 - self.elapsed * .012)
        # A velocidade aumenta gradualmente, com teto para manter a jogabilidade.
        speed = min(255.0, 105.0 + self.elapsed * 2.0)
        return spawn_interval, speed

    def update(self, dt):
        if self.hud.paused or self.end_state is not None:
            if self.end_state is not None:
                self.end_timer += dt
            return

        self.elapsed += dt
        self._update_scrolling(self.clouds, dt)
        self._update_scrolling(self.islands, dt)

        bounds = pygame.Rect(
            8, self.hud.playable_top, self.width - 16,
            self.height - self.hud.playable_top - 10)
        for index, player in enumerate(self.players):
            player.update(dt, bounds)
            if player.can_shoot():
                start = (player.rect.centerx, player.rect.top + 12)
                self.projectiles.append(
                    Projectile(self.projectile_images[index], start, -560))

        spawn_interval, enemy_speed = self._difficulty()
        self.spawn_timer -= dt
        living_players = [player for player in self.players if player.alive]
        if self.spawn_timer <= 0 and living_players:
            x = random.randint(60, self.width - 60)
            self.enemies.append(Cicada(
                self.enemy_asset_path, x, random.randint(-100, -55),
                enemy_speed))
            self.spawn_timer = spawn_interval

        for enemy in self.enemies:
            enemy.update(dt)
            if enemy.state == "fly":
                for player in living_players:
                    if enemy.hitbox.colliderect(player.hitbox):
                        if player.take_damage():
                            enemy.hit()
                        break
            if enemy.state == "fly" and enemy.rect.top > self.height:
                enemy.alive = False

        for projectile in self.projectiles:
            projectile.update(dt)
            if not projectile.alive:
                continue
            for enemy in self.enemies:
                if enemy.state == "fly" and projectile.rect.colliderect(enemy.hitbox):
                    projectile.alive = False
                    enemy.hit()
                    self.score += self.enemy_base_score
                    break

        self.enemies = [enemy for enemy in self.enemies if enemy.alive]
        self.projectiles = [shot for shot in self.projectiles if shot.alive]

        self._update_collectible(dt)

        if self.score >= WIN_SCORE:
            self.end_state = "victory"
        elif all(not player.alive for player in self.players):
            self.end_state = "defeat"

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
        bob = math.sin(item["age"] * 4) * 6
        item["rect"].center = (item["x"], round(item["y"] + bob))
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
            return
        if self.mode == "duo":
            partner = self.players[1 - collector_index]
            if partner.lives < 3:
                partner.lives += 1
                return
        self.score += 100

    def draw(self):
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

        # Barra de progresso para a meta de 25.000 pontos.
        bar_width = 260
        bar_rect = pygame.Rect((self.width - bar_width) // 2, 74, bar_width, 9)
        pygame.draw.rect(self.screen, (35, 22, 57), bar_rect, border_radius=5)
        progress = min(1.0, self.score / WIN_SCORE)
        fill = bar_rect.copy()
        fill.width = round(bar_width * progress)
        pygame.draw.rect(self.screen, (246, 190, 74), fill, border_radius=5)

        if self.end_state:
            self._draw_end_screen()

    def _draw_end_screen(self):
        overlay = pygame.Surface((self.width, self.height), pygame.SRCALPHA)
        overlay.fill((12, 7, 28, 205))
        self.screen.blit(overlay, (0, 0))
        title = "VITORIA!" if self.end_state == "victory" else "FIM DE JOGO"
        color = (255, 220, 120) if self.end_state == "victory" else (255, 130, 130)
        text = self.font.render(title, True, color)
        score = self.font.render(f"PONTUACAO: {self.score}", True, (255, 255, 255))
        hint = pygame.font.Font(None, 28).render(
            "ESC - voltar ao menu", True, (230, 220, 245))
        self.screen.blit(text, text.get_rect(center=(self.width // 2, self.height // 2 - 45)))
        self.screen.blit(score, score.get_rect(center=(self.width // 2, self.height // 2 + 5)))
        self.screen.blit(hint, hint.get_rect(center=(self.width // 2, self.height // 2 + 55)))
