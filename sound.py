"""sound.py - загрузка звуков и позиционное воспроизведение."""
import os
import math
import arcade


ASSETS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "sounds")

_FILES = {
    "step": "playerFootsteps.wav",
    "minotaur_step": "minotaurFootsteps.wav",
    "chest": "chestAction.wav",
    "torch": "torchBurning.wav",
    "water": "waterStep.wav",
}


class SoundBank:
    def __init__(self):
        self.sounds = {}
        for key, fname in _FILES.items():
            path = os.path.join(ASSETS, fname)
            if not os.path.exists(path):
                print(f"[sound] НЕТ файла: {path}")
                continue
            try:
                self.sounds[key] = arcade.Sound(path)
                print(f"[sound] загружен: {key} <- {fname}")
            except Exception as e:
                print(f"[sound] ОШИБКА загрузки {key}: {e}")

    def play(self, key, volume=1.0, pan=0.0):
        snd = self.sounds.get(key)
        if snd is None or volume <= 0.02:
            return
        try:
            snd.play(volume=min(1.0, volume), pan=max(-1.0, min(1.0, pan)))
        except Exception as e:
            print(f"[sound] ОШИБКА play {key}: {e}")

    def play_at(self, key, sx, sy, lx, ly, max_dist=1400.0, base=0.8):
        dx = sx - lx
        dist = math.hypot(dx, sy - ly)
        if dist > max_dist:
            return
        self.play(key, (1 - dist / max_dist) * base, dx / 400)

    def start_loop(self, key, volume=0.3, pan=0.0):
        snd = self.sounds.get(key)
        if snd is None or volume <= 0.02:
            return None
        try:
            return snd.play(volume=min(1.0, volume),
                            pan=max(-1.0, min(1.0, pan)), loop=True)
        except Exception:
            return None

    def set_loop(self, handle, volume, pan):
        if handle is None:
            return
        try:
            handle.volume = max(0.0, min(1.0, volume))
        except Exception:
            pass
        try:
            handle.pan = max(-1.0, min(1.0, pan))
        except Exception:
            pass

    def stop_loop(self, handle):
        if handle is None:
            return
        try:
            handle.pause()
        except Exception:
            pass