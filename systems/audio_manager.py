from pathlib import Path
import pygame


class AudioManager:
    """Carrega e controla músicas/efeitos do Gato Arcano."""

    def __init__(self, project_root: Path):
        self.root = Path(project_root) / "assets" / "sons"
        self.master_volume = 1.0
        self.volume_level = 3
        self.music_key = None
        self.sounds = {}
        self.music_files = {
            "menu": "musicas/menu.wav",
            "fase": "musicas/fase_ceu.wav",
            "intensa": "musicas/fase_ceu_intensa.wav",
            "climax": "musicas/fase_ceu_climax.wav",
            "final": "musicas/final.wav",
        }
        self.effect_files = {
            "interface.clique": "efeitos/interface/clique.ogg",
            "interface.selecionar": "efeitos/interface/selecionar.ogg",
            "interface.confirmar": "efeitos/interface/confirmar.ogg",
            "interface.voltar": "efeitos/interface/voltar.ogg",
            "interface.fechar": "efeitos/interface/fechar.ogg",
            "interface.erro": "efeitos/interface/erro.ogg",
            "interface.alternar": "efeitos/interface/alternar.ogg",
            "player1.disparo": "efeitos/jogador_1/disparo_dourado.wav",
            "player1.impacto": "efeitos/jogador_1/impacto_magico.wav",
            "player1.dano": "efeitos/jogador_1/dano.wav",
            "player1.morte": "efeitos/jogador_1/morte.wav",
            "player2.disparo": "efeitos/jogador_2/disparo_azul.wav",
            "player2.impacto": "efeitos/jogador_2/impacto_magico.wav",
            "player2.dano": "efeitos/jogador_2/dano.wav",
            "player2.morte": "efeitos/jogador_2/morte.wav",
            "cigarra.dano": "efeitos/cigarra/dano.ogg",
            "cigarra.morte": "efeitos/cigarra/morte_explosao.ogg",
            "pontuacao.pontos": "efeitos/pontuacao/pontos.ogg",
            "pontuacao.bonus": "efeitos/pontuacao/bonus.ogg",
            "ambiente.magico": "efeitos/ambiente/ambiente_magico_loop.ogg",
        }
        self.cicada_flight = self._load_sound("efeitos/cigarra/voo_loop.ogg")
        if pygame.mixer.get_init():
            for key, relative in self.effect_files.items():
                self.sounds[key] = self._load_sound(relative)

    def _load_sound(self, relative):
        path = self.root / relative
        if not path.is_file() or not pygame.mixer.get_init():
            return None
        try:
            sound = pygame.mixer.Sound(str(path))
            sound.set_volume(self.master_volume)
            return sound
        except pygame.error:
            return None

    def play_effect(self, key, loops=0):
        sound = self.sounds.get(key)
        if sound is None:
            return None
        try:
            channel = sound.play(loops=loops)
            if channel:
                channel.set_volume(self.master_volume)
            return channel
        except pygame.error:
            return None

    def play_cicada_flight(self, active):
        if self.cicada_flight is None:
            return
        try:
            if active:
                channel = getattr(self, "cicada_flight_channel", None)
                if not channel or not channel.get_busy():
                    self.cicada_flight_channel = self.cicada_flight.play(loops=-1)
                    if self.cicada_flight_channel:
                        self.cicada_flight_channel.set_volume(self.master_volume * 0.30)
            else:
                channel = getattr(self, "cicada_flight_channel", None)
                if channel:
                    channel.stop()
                    self.cicada_flight_channel = None
        except pygame.error:
            pass

    def play_ambient_loop(self, active):
        sound = self.sounds.get("ambiente.magico")
        if sound is None:
            return
        try:
            channel = getattr(self, "ambient_channel", None)
            if active:
                if not channel or not channel.get_busy():
                    self.ambient_channel = sound.play(loops=-1)
                    if self.ambient_channel:
                        self.ambient_channel.set_volume(self.master_volume * 0.16)
            elif channel:
                channel.stop()
                self.ambient_channel = None
        except pygame.error:
            pass

    def play_music(self, key, loops=-1, force=False):
        if not pygame.mixer.get_init():
            return
        relative = self.music_files.get(key)
        if relative is None:
            return
        if self.music_key == key and not force:
            return
        path = self.root / relative
        if not path.is_file():
            return
        try:
            pygame.mixer.music.load(str(path))
            pygame.mixer.music.set_volume(self.master_volume * 0.55)
            pygame.mixer.music.play(loops)
            self.music_key = key
        except pygame.error:
            self.music_key = None

    def set_volume_level(self, level):
        # 0=mudo, 1=baixo, 2=médio, 3=alto.
        self.volume_level = max(0, min(3, int(level)))
        self.master_volume = (0.0, 0.25, 0.60, 1.0)[self.volume_level]
        if pygame.mixer.get_init():
            pygame.mixer.music.set_volume(self.master_volume * 0.55)
        for sound in self.sounds.values():
            if sound:
                sound.set_volume(self.master_volume)
        if self.cicada_flight:
            self.cicada_flight.set_volume(self.master_volume * 0.30)
        for channel_name, multiplier in (("cicada_flight_channel", 0.30),
                                         ("ambient_channel", 0.16)):
            channel = getattr(self, channel_name, None)
            if channel:
                try:
                    channel.set_volume(self.master_volume * multiplier)
                except pygame.error:
                    pass

    def stop_music(self):
        if pygame.mixer.get_init():
            pygame.mixer.music.stop()
        self.music_key = None
