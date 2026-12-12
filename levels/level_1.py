from pathlib import Path
import math
import random

import pygame

from ui.hud import GameHUD


LOGICAL_WIDTH = 1280
LOGICAL_HEIGHT = 720
WIN_SCORE = 10000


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
                 shoot_key, player_index, audio_manager=None,
                 character_type=None):
        self.asset_path = asset_root / player_folder
        self.controls = controls
        self.character_type = character_type or ("pink" if player_index == 0 else "black")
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

        if self.character_type == "pink":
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
        left_pressed = bool(keys[self.controls["left"]])
        right_pressed = bool(keys[self.controls["right"]])

        # Turning é uma animação específica do comando de retorno:
        # seta esquerda no P1 e A no P2. Ela não é acionada ao virar para a direita.
        if left_pressed and self.facing_right and self.state != "turn":
            self.facing_right = False
            self._set_state("turn")

        if moving:
            direction = direction.normalize()
            self.position += direction * self.speed * dt

            # O retorno para a direita apenas muda a orientação; não toca turning.
            if right_pressed and not left_pressed:
                self.facing_right = True

            if self.state == "turn":
                turn_duration = len(self.animations["turn"]) * 0.12
                if self.state_timer >= turn_duration:
                    self._set_state("move")
            else:
                self._set_state("move")
        else:
            if self.state == "turn":
                turn_duration = len(self.animations["turn"]) * 0.12
                if self.state_timer >= turn_duration:
                    self._set_state("idle")
            elif self.was_moving:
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
        if not self.alive or self.state in ("turn", "damage", "death"):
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
    """Projétil animado que avança horizontalmente da esquerda para a direita."""

    def __init__(self, flight_frames, impact_frames, position, velocity,
                 audio=None, player_index=0):
        self.flight_frames = flight_frames
        self.impact_frames = impact_frames
        self.frames = flight_frames
        self.frame_index = 0
        self.frame_timer = 0.0
        self.image = self.frames[0]
        self.position = pygame.Vector2(position)
        self.velocity = float(velocity)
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
            # Os jogadores ficam à esquerda e as cigarras vêm da direita.
            self.position.x += self.velocity * dt

        self.image = self.frames[min(self.frame_index, len(self.frames) - 1)]
        self.rect = self.image.get_rect(
            center=(round(self.position.x), round(self.position.y))
        )
        if not self.impacting and self.rect.left > LOGICAL_WIDTH:
            self.alive = False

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
    """Tela final com composição independente para derrota e vitória."""

    def __init__(self, screen, game_over_root, victory_root, mode="solo"):
        self.screen = screen
        self.root = Path(game_over_root)
        self.victory_root = Path(victory_root)
        self.mode = mode
        self.width, self.height = screen.get_size()
        self.scale = min(self.width / 1280, self.height / 720)
        self._build_game_over()
        self._build_victory()

    def _size(self, width, height):
        return (max(1, round(width * self.scale)),
                max(1, round(height * self.scale)))

    def _load(self, path, size=None, cover=False):
        if not path.is_file():
            raise FileNotFoundError(f"Asset não encontrado: {path}")
        image = pygame.image.load(str(path)).convert_alpha()
        if cover:
            target_w, target_h = self.width, self.height
            factor = max(target_w / image.get_width(), target_h / image.get_height())
            scaled = pygame.transform.smoothscale(
                image, (max(1, round(image.get_width() * factor)),
                        max(1, round(image.get_height() * factor))))
            crop = pygame.Rect((scaled.get_width()-target_w)//2,
                               (scaled.get_height()-target_h)//2,
                               target_w, target_h)
            return scaled.subsurface(crop).copy()
        if size:
            image = pygame.transform.smoothscale(image, size)
        return image

    def _build_game_over(self):
        # O background já contém os dois gatos e deve cobrir toda a tela.
        self.game_background = self._load(
            self.root / "background" / "fundo_game_over.png", cover=True)
        ui = self.root / "ui"
        buttons = self.root / "botoes"

        self.game_title = self._load(
            ui / "Game Over em Ouro e Roxo.png", self._size(540, 180))
        self.game_score_panel = self._load(
            ui / "Placar Final Roxo e Dourado.png", self._size(440, 156))
        self.game_retry = self._load(
            buttons / "reiniciar.png", self._size(330, 67))
        self.game_menu = self._load(
            buttons / "menu_principal.png", self._size(330, 68))

        cx = self.width // 2
        self.game_title_rect = self.game_title.get_rect(
            center=(cx, round(self.height * .19)))
        self.game_score_rect = self.game_score_panel.get_rect(
            center=(cx, round(self.height * .43)))
        self.game_retry_rect = self.game_retry.get_rect(
            center=(cx, round(self.height * .64)))
        self.game_menu_rect = self.game_menu.get_rect(
            center=(cx, round(self.height * .76)))

        # Os dígitos próprios da pasta game_over são pequenos, transparentes
        # e têm dimensões consistentes; usamos todos de 0 a 9.
        self.digits = {}
        digits_root = self.root / "numeros"
        digit_height = max(1, round(38 * self.scale))
        for number in range(10):
            path = digits_root / f"numero_{number}.png"
            source = self._load(path)
            factor = digit_height / max(1, source.get_height())
            self.digits[str(number)] = pygame.transform.smoothscale(
                source, (max(1, round(source.get_width()*factor)), digit_height))

    def _build_victory(self):
        # O background também cobre a tela inteira; os elementos são
        # escalados separadamente para preservar a composição.
        self.victory_background = self._load(
            self.victory_root / "background_victory.png", cover=True)
        banner_path = next(
            (p for p in self.victory_root.iterdir()
             if p.is_file() and p.suffix.lower() == ".png"
             and "Pixelada" in p.name),
            None)
        if banner_path is None:
            raise FileNotFoundError(
                f"Banner de vitória não encontrado em {self.victory_root}")
        self.victory_banner = self._load(banner_path, self._size(690, 276))

        cat_name = ("gato_rosa_vitoria_separado.png" if self.mode == "solo"
                    else "gatos_vitoria_dupla_separado.png")
        cat_max = (260, 390) if self.mode == "solo" else (350, 390)
        self.victory_cat = self._load(
            self.victory_root / cat_name, self._size(*cat_max))
        self.victory_retry = self._load(
            self.victory_root / "reiniciar.png", self._size(260, 53))
        self.victory_menu = self._load(
            self.victory_root / "menu_principal.png", self._size(260, 54))

        cx = self.width // 2
        self.victory_banner_rect = self.victory_banner.get_rect(
            center=(cx, round(self.height * .22)))
        self.victory_cat_rect = self.victory_cat.get_rect(
            center=(cx, round(self.height * .62)))
        self.victory_retry_rect = self.victory_retry.get_rect(
            center=(round(cx - 145*self.scale), round(self.height * .91)))
        self.victory_menu_rect = self.victory_menu.get_rect(
            center=(round(cx + 145*self.scale), round(self.height * .91)))

    def handle_event(self, event):
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.current_state == "victory":
                if self.victory_retry_rect.collidepoint(event.pos):
                    return "restart"
                if self.victory_menu_rect.collidepoint(event.pos):
                    return "menu"
            else:
                if self.game_retry_rect.collidepoint(event.pos):
                    return "restart"
                if self.game_menu_rect.collidepoint(event.pos):
                    return "menu"
        return None

    def draw(self, score, victory=False, mouse_position=(0, 0)):
        self.current_state = "victory" if victory else "defeat"
        if victory:
            self.screen.blit(self.victory_background, (0, 0))
            self.screen.blit(self.victory_cat, self.victory_cat_rect)
            self.screen.blit(self.victory_banner, self.victory_banner_rect)
            self.screen.blit(self.victory_retry, self.victory_retry_rect)
            self.screen.blit(self.victory_menu, self.victory_menu_rect)
            buttons = ((self.victory_retry, self.victory_retry_rect),
                       (self.victory_menu, self.victory_menu_rect))
        else:
            self.screen.blit(self.game_background, (0, 0))
            # Sem a moldura/painel de fundo: somente os elementos individuais
            # sobre o cenário em tela cheia.
            self.screen.blit(self.game_title, self.game_title_rect)
            self.screen.blit(self.game_score_panel, self.game_score_rect)
            self.screen.blit(self.game_retry, self.game_retry_rect)
            self.screen.blit(self.game_menu, self.game_menu_rect)

            score_text = str(max(0, min(WIN_SCORE, int(score))))
            images = [self.digits[ch] for ch in score_text]
            gap = max(2, round(8 * self.scale))
            total = sum(img.get_width() for img in images) + gap * (len(images)-1)
            x = self.game_score_rect.centerx - total // 2
            y = self.game_score_rect.centery + round(22*self.scale)
            for img in images:
                self.screen.blit(img, img.get_rect(midleft=(x, y)))
                x += img.get_width() + gap
            buttons = ((self.game_retry, self.game_retry_rect),
                       (self.game_menu, self.game_menu_rect))

        for image, rect in buttons:
            if rect.collidepoint(mouse_position):
                pygame.draw.rect(self.screen, (255, 225, 130), rect,
                                 max(1, round(2*self.scale)),
                                 border_radius=max(1, round(12*self.scale)))


class Level1:
    """Fase solo/duo, combate, áudio, meta de 10 mil e telas finais."""

    def __init__(self, screen, mode="solo", audio_manager=None,
                 selected_character="pink"):
        if mode not in {"solo", "duo"}:
            raise ValueError("O modo deve ser 'solo' ou 'duo'.")
        self.screen = screen
        self.width, self.height = screen.get_size()
        self.mode = mode
        self.selected_character = selected_character if selected_character in {"pink", "black"} else "pink"
        self.audio = audio_manager
        self.mouse_position = (0, 0)
        self.project_root = Path(__file__).resolve().parents[1]
        images_root = self.project_root / "assets" / "imagens"
        self.character_root = images_root / "characters"
        self.level_assets = images_root / "level" / "Assets_Cenario_Gato_Arcano"
        self.ui_assets = images_root / "controls_and_ui"
        self.game_over_root = images_root / "game_over"
        self.victory_root = images_root / "victory"

        self.background = self._load_background(images_root / "menu" / "background fase.png")
        self.clouds = self._create_scrolling("nuvens", [
            (120, 105, 13, 220, 110), (520, 205, 18, 250, 125),
            (930, 95, 15, 230, 115), (1380, 290, 20, 260, 130),
            (1780, 150, 12, 220, 110)])
        self.islands = self._create_scrolling("ilhas", [
            (260, 455, 12, 175, 175), (850, 525, 16, 185, 185),
            (1450, 420, 10, 165, 165)])

        self.players = self._create_players()
        self.hud = GameHUD(self.screen, self.ui_assets, self.mode, self.audio, self.players)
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
        self.end_screen = GameOverScreen(self.screen, self.game_over_root, self.victory_root, self.mode)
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
        if self.mode == "solo":
            if self.selected_character == "black":
                return [AnimatedPlayer(
                    root, "assets player 2", (self.width * .27, self.height * .55),
                    {"left": pygame.K_a, "right": pygame.K_d,
                     "up": pygame.K_w, "down": pygame.K_s},
                    pygame.K_f, 0, self.audio, character_type="black")]
            return [AnimatedPlayer(
                root, "assets player 1", (self.width * .27, self.height * .55),
                {"left": pygame.K_LEFT, "right": pygame.K_RIGHT,
                 "up": pygame.K_UP, "down": pygame.K_DOWN},
                pygame.K_SPACE, 0, self.audio, character_type="pink")]

        return [
            AnimatedPlayer(
                root, "assets player 1", (self.width * .27, self.height * .55),
                {"left": pygame.K_LEFT, "right": pygame.K_RIGHT,
                 "up": pygame.K_UP, "down": pygame.K_DOWN},
                pygame.K_SPACE, 0, self.audio, character_type="pink"),
            AnimatedPlayer(
                root, "assets player 2", (self.width * .42, self.height * .70),
                {"left": pygame.K_a, "right": pygame.K_d,
                 "up": pygame.K_w, "down": pygame.K_s},
                pygame.K_f, 1, self.audio, character_type="black"),
        ]

    def _load_projectile_animations(self):
        base = self.character_root / "Assets_Projeteis_Players"
        flight, impact = [], []

        def fit_frame(path, canvas_size):
            if not path.is_file():
                raise FileNotFoundError(f"Asset de projétil não encontrado: {path}")
            source = pygame.image.load(str(path)).convert_alpha()
            max_width, max_height = canvas_size
            factor = min(
                max_width / max(1, source.get_width()),
                max_height / max(1, source.get_height()),
            )
            size = (
                max(1, round(source.get_width() * factor)),
                max(1, round(source.get_height() * factor)),
            )
            source = pygame.transform.smoothscale(source, size)
            canvas = pygame.Surface(canvas_size, pygame.SRCALPHA)
            canvas.blit(source, source.get_rect(center=canvas.get_rect().center))
            return canvas

        for folder in ("player_1_dourado", "player_2_azul"):
            path = base / folder
            # Os sprites 03 e 04 já apontam para a direita. Mantemos sua
            # orientação e apenas encaixamos cada quadro sem deformá-lo.
            # Usa o disparo de energia: é o sprite horizontal com ponta
            # voltada para a direita. Não alternamos desenhos de formatos
            # diferentes como se fossem quadros da mesma animação.
            flight_frames = [
                fit_frame(path / "04_disparo_energia.png", (58, 34))
            ]
            impact_frames = [
                fit_frame(path / filename, (48, 44))
                for filename in (
                    "05_explosao_impacto.png",
                    "06_fragmentos_magicos.png",
                )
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
                # O gato dispara sempre para a direita, em direção às cigarras.
                start = (player.rect.right + 8, player.rect.centery)
                self.projectiles.append(Projectile(
                    self.projectile_frames[index], self.impact_frames[index],
                    start, 560, self.audio, index))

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
