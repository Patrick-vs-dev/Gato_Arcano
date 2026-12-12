from pathlib import Path

import pygame


LOGICAL_WIDTH = 1280
LOGICAL_HEIGHT = 720


class AnimatedPlayer:
    """Personagem controlável com animação e hitbox independente do sprite."""

    def __init__(
        self,
        asset_root: Path,
        player_folder: str,
        idle_folder: str,
        moving_folder: str,
        position: tuple[int, int],
        controls: dict[str, int],
        moving_prefix: str | None = None,
        target_height: int = 112,
    ):
        self.asset_root = asset_root
        self.player_folder = player_folder
        self.controls = controls
        self.speed = 285.0
        self.animation_interval = 0.12
        self.animation_timer = 0.0
        self.frame_index = 0
        self.facing_right = True

        player_path = asset_root / player_folder
        self.idle_frames = self._load_frames(
            player_path / idle_folder,
            prefix="idle_flight_" if player_folder == "assets player 1" else "frame_",
            target_height=target_height,
        )
        self.moving_frames = self._load_frames(
            player_path / moving_folder,
            prefix=moving_prefix,
            target_height=target_height,
        )

        if not self.idle_frames:
            raise FileNotFoundError(
                f"Nenhum frame de voo parado encontrado em {player_path / idle_folder}"
            )
        if not self.moving_frames:
            # Se a animação de movimento ainda não estiver disponível,
            # o personagem continua jogável usando os frames de voo parado.
            self.moving_frames = self.idle_frames

        self.image = self.idle_frames[0]
        self.position = pygame.Vector2(position)
        self.rect = self.image.get_rect(center=(round(self.position.x), round(self.position.y)))
        self.hitbox = pygame.Rect(0, 0, 1, 1)
        self._update_hitbox()

    @staticmethod
    def _load_frames(
        folder: Path,
        prefix: str | None,
        target_height: int,
    ) -> list[pygame.Surface]:
        if not folder.is_dir():
            return []

        paths = sorted(folder.glob("*.png"))
        if prefix:
            paths = [path for path in paths if path.name.startswith(prefix)]

        frames = []
        for path in paths:
            image = pygame.image.load(str(path)).convert_alpha()
            original_width, original_height = image.get_size()

            if original_height <= 0:
                continue

            scale = target_height / original_height
            new_size = (
                max(1, round(original_width * scale)),
                max(1, round(original_height * scale)),
            )
            frames.append(pygame.transform.smoothscale(image, new_size))

        return frames

    def _update_hitbox(self) -> None:
        # A hitbox considera o corpo central do gato e não o brilho/capa.
        width = max(24, round(self.rect.width * 0.52))
        height = max(20, round(self.rect.height * 0.43))
        self.hitbox.size = (width, height)
        self.hitbox.center = (
            self.rect.centerx,
            self.rect.centery + round(self.rect.height * 0.12),
        )

    def update(self, dt: float, bounds: pygame.Rect) -> None:
        keys = pygame.key.get_pressed()
        direction = pygame.Vector2(0, 0)

        if keys[self.controls["left"]]:
            direction.x -= 1
        if keys[self.controls["right"]]:
            direction.x += 1
        if keys[self.controls["up"]]:
            direction.y -= 1
        if keys[self.controls["down"]]:
            direction.y += 1

        moving = direction.length_squared() > 0

        if moving:
            direction = direction.normalize()
            self.position += direction * self.speed * dt
            self.facing_right = direction.x >= 0 if direction.x != 0 else self.facing_right

        half_w = self.rect.width / 2
        half_h = self.rect.height / 2
        self.position.x = max(bounds.left + half_w, min(bounds.right - half_w, self.position.x))
        self.position.y = max(bounds.top + half_h, min(bounds.bottom - half_h, self.position.y))

        self.animation_timer += dt
        frames = self.moving_frames if moving else self.idle_frames

        if self.animation_timer >= self.animation_interval:
            elapsed_frames = int(self.animation_timer / self.animation_interval)
            self.frame_index = (self.frame_index + elapsed_frames) % len(frames)
            self.animation_timer %= self.animation_interval

        self.image = frames[self.frame_index % len(frames)]

        if not self.facing_right:
            self.image = pygame.transform.flip(self.image, True, False)

        self.rect = self.image.get_rect(
            center=(round(self.position.x), round(self.position.y))
        )
        self._update_hitbox()

    def draw(self, surface: pygame.Surface) -> None:
        surface.blit(self.image, self.rect)


class ScrollingSprite:
    """Sprite decorativo que atravessa a tela e reaparece pela direita."""

    def __init__(
        self,
        image: pygame.Surface,
        x: float,
        y: float,
        speed: float,
        max_width: int | None = None,
        max_height: int | None = None,
    ):
        self.image = image
        if max_width and max_height:
            self.image = self._fit(image, (max_width, max_height))

        self.x = float(x)
        self.y = float(y)
        self.speed = float(speed)
        self.rect = self.image.get_rect(topleft=(round(self.x), round(self.y)))

    @staticmethod
    def _fit(
        image: pygame.Surface,
        max_size: tuple[int, int],
    ) -> pygame.Surface:
        width, height = image.get_size()
        max_width, max_height = max_size
        scale = min(max_width / width, max_height / height, 1.0)
        return pygame.transform.smoothscale(
            image,
            (max(1, round(width * scale)), max(1, round(height * scale))),
        )

    def update(self, dt: float, screen_width: int) -> None:
        self.x -= self.speed * dt
        if self.x + self.rect.width < 0:
            self.x = screen_width + self.rect.width
        self.rect.topleft = (round(self.x), round(self.y))

    def draw(self, surface: pygame.Surface) -> None:
        surface.blit(self.image, self.rect)


class Level1:
    """Primeira fase: cenário mágico com suporte a um ou dois jogadores."""

    def __init__(self, screen: pygame.Surface, mode: str = "solo"):
        if mode not in {"solo", "duo"}:
            raise ValueError("O modo da fase deve ser 'solo' ou 'duo'.")

        self.screen = screen
        self.width, self.height = screen.get_size()
        self.mode = mode
        self.paused = False

        project_root = Path(__file__).resolve().parents[1]
        self.menu_assets = project_root / "assets" / "imagens" / "menu"
        self.scenery_assets = (
            self.menu_assets / "Assets_Cenario_Gato_Arcano"
        )

        self.background = self._load_background(
            self.menu_assets / "background fase.png"
        )

        self.clouds = self._create_clouds()
        self.islands = self._create_islands()
        self.players = self._create_players()

        self.font = pygame.font.Font(None, 30)
        self.title_font = pygame.font.Font(None, 38)

    def _load_background(self, path: Path) -> pygame.Surface:
        if not path.is_file():
            raise FileNotFoundError(f"Background da fase não encontrado: {path}")

        image = pygame.image.load(str(path)).convert()
        source_width, source_height = image.get_size()

        # Preenche a tela mantendo a proporção; corta apenas as laterais excedentes.
        scale = max(self.width / source_width, self.height / source_height)
        new_size = (
            round(source_width * scale),
            round(source_height * scale),
        )
        image = pygame.transform.smoothscale(image, new_size)

        crop_x = (new_size[0] - self.width) // 2
        crop_y = (new_size[1] - self.height) // 2
        return image.subsurface(
            pygame.Rect(crop_x, crop_y, self.width, self.height)
        ).copy()

    def _load_image(self, relative_path: str) -> pygame.Surface:
        path = self.scenery_assets / relative_path
        if not path.is_file():
            raise FileNotFoundError(f"Asset de cenário não encontrado: {path}")
        return pygame.image.load(str(path)).convert_alpha()

    def _create_clouds(self) -> list[ScrollingSprite]:
        cloud_dir = self.scenery_assets / "nuvens"
        cloud_paths = sorted(cloud_dir.glob("*.png"))
        if not cloud_paths:
            raise FileNotFoundError(f"Nenhuma nuvem encontrada em {cloud_dir}")

        placements = [
            (120, 105, 13.0, 220, 110),
            (520, 205, 18.0, 250, 125),
            (930, 95, 15.0, 230, 115),
            (1380, 290, 20.0, 260, 130),
            (1780, 150, 12.0, 220, 110),
        ]

        clouds = []
        for index, (x, y, speed, max_w, max_h) in enumerate(placements):
            image = self._load_image(
                f"nuvens/{cloud_paths[index % len(cloud_paths)].name}"
            )
            clouds.append(
                ScrollingSprite(image, x, y, speed, max_w, max_h)
            )
        return clouds

    def _create_islands(self) -> list[ScrollingSprite]:
        island_dir = self.scenery_assets / "ilhas"
        island_paths = sorted(island_dir.glob("*.png"))
        if not island_paths:
            raise FileNotFoundError(f"Nenhuma ilha encontrada em {island_dir}")

        placements = [
            (260, 455, 12.0, 175, 175),
            (850, 525, 16.0, 185, 185),
            (1450, 420, 10.0, 165, 165),
        ]

        islands = []
        for index, (x, y, speed, max_w, max_h) in enumerate(placements):
            image = self._load_image(
                f"ilhas/{island_paths[index % len(island_paths)].name}"
            )
            islands.append(
                ScrollingSprite(image, x, y, speed, max_w, max_h)
            )
        return islands

    def _create_players(self) -> list[AnimatedPlayer]:
        player_root = self.menu_assets

        player_one = AnimatedPlayer(
            asset_root=player_root,
            player_folder="assets player 1",
            idle_folder="idle_flight",
            moving_folder="movement",
            position=(self.width * 0.28, self.height * 0.53),
            controls={
                "left": pygame.K_LEFT,
                "right": pygame.K_RIGHT,
                "up": pygame.K_UP,
                "down": pygame.K_DOWN,
            },
            moving_prefix="movement_",
            target_height=112,
        )

        players = [player_one]

        if self.mode == "duo":
            player_two = AnimatedPlayer(
                asset_root=player_root,
                player_folder="assets player 2",
                idle_folder="idle_flight",
                moving_folder="dash",
                position=(self.width * 0.42, self.height * 0.68),
                controls={
                    "left": pygame.K_a,
                    "right": pygame.K_d,
                    "up": pygame.K_w,
                    "down": pygame.K_s,
                },
                moving_prefix="frame_",
                target_height=112,
            )
            players.append(player_two)

        return players

    def handle_events(self, events: list[pygame.event.Event]) -> str | None:
        for event in events:
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    return "menu"
                if event.key == pygame.K_p:
                    self.paused = not self.paused
        return None

    def update(self, dt: float) -> None:
        if self.paused:
            return

        for cloud in self.clouds:
            cloud.update(dt, self.width)

        for island in self.islands:
            island.update(dt, self.width)

        bounds = pygame.Rect(8, 55, self.width - 16, self.height - 70)
        for player in self.players:
            player.update(dt, bounds)

    def draw(self) -> None:
        self.screen.blit(self.background, (0, 0))

        for cloud in self.clouds:
            cloud.draw(self.screen)

        for island in self.islands:
            island.draw(self.screen)

        for player in self.players:
            player.draw(self.screen)

        self._draw_hud()

        if self.paused:
            self._draw_pause_overlay()

    def _draw_hud(self) -> None:
        title = self.title_font.render("FASE 01", True, (255, 232, 178))
        self.screen.blit(title, (24, 18))

        mode_text = "MODO DUO" if self.mode == "duo" else "MODO SOLO"
        mode_surface = self.font.render(mode_text, True, (255, 245, 220))
        self.screen.blit(
            mode_surface,
            (self.width - mode_surface.get_width() - 24, 24),
        )

        help_text = "P: pausar  |  ESC: voltar ao menu"
        help_surface = self.font.render(help_text, True, (255, 245, 220))
        self.screen.blit(
            help_surface,
            (24, self.height - help_surface.get_height() - 18),
        )

    def _draw_pause_overlay(self) -> None:
        overlay = pygame.Surface((self.width, self.height), pygame.SRCALPHA)
        overlay.fill((15, 8, 35, 165))
        self.screen.blit(overlay, (0, 0))

        paused_text = self.title_font.render(
            "PAUSADO", True, (255, 232, 178)
        )
        self.screen.blit(
            paused_text,
            paused_text.get_rect(center=(self.width // 2, self.height // 2)),
        )
