"""Логика мира, лабиринт, игрок, камера, темнота, анимации"""
import random
import arcade


TILE_SIZE = 32
PLAYER_SPEED = 200
PLAYER_RADIUS = 10
TORCH_RADIUS = 150


class Maze:
    """Карта и генерация лабиринта"""

    def __init__(self, seed, width_tiles, height_tiles):
        self.seed = seed
        self.width = width_tiles
        self.height = height_tiles
        self.grid = []
        self._generate()

    def _generate(self):
        # TODO построить лабиринт бэктрекингом, детерминированно по seed
        pass

    def is_wall(self, x, y):
        # TODO вернуть стену или проход, с проверкой границ
        pass

    def find_spawn_points(self, count):
        # TODO bfs от центра, вернуть count свободных клеток
        pass

    def find_exit(self):
        # TODO самая дальняя клетка от центра, тоже через bfs
        pass

    def draw(self):
        # TODO отрисовать стены и пол, только видимые тайлы
        pass


class Animation:

    def __init__(self, frames, frame_duration=0.1):
        self.frames = frames
        self.frame_duration = frame_duration
        self.current_frame = 0
        self.timer = 0.0

    def update(self, dt):
        self.timer += dt
        if self.timer >= self.frame_duration:
            self.timer = 0.0
            self.current_frame = (self.current_frame + 1) % len(self.frames)

    def get_texture(self):
        return self.frames[self.current_frame]


class Player:
    """Позиция, движение и анимации персонажа"""

    def __init__(self, x, y):
        self.x = x
        self.y = y
        self.dx = 0.0
        self.dy = 0.0
        self.radius = PLAYER_RADIUS
        self.torch_on = True
        self.facing = "down"
        self.current_animation = "idle"
        self.animations = {
            "idle": None,
            "walk": None,
            "torch_on": None,
            "torch_off": None,
        }

    def update(self, dt, maze):
        # TODO движение с коллизиями и скольжением
        # TODO выбрать анимацию по dx, dy и facing
        if self.animations.get(self.current_animation):
            self.animations[self.current_animation].update(dt)

    def set_animation(self, name):
        if name != self.current_animation:
            self.current_animation = name
            anim = self.animations.get(name)
            if anim:
                anim.current_frame = 0
                anim.timer = 0.0

    def toggle_torch(self):
        # TODO переключить факел и звук горения
        self.torch_on = not self.torch_on

    def draw(self):
        # TODO нарисовать текущий кадр анимации
        pass


class GameView(arcade.View):
    """Игровой вид"""

    def __init__(self, seed=42, width_tiles=41, height_tiles=41):
        super().__init__()
        self.maze = Maze(seed, width_tiles, height_tiles)
        self.world_width = width_tiles * TILE_SIZE
        self.world_height = height_tiles * TILE_SIZE
        self.player = Player(TILE_SIZE * 1.5, TILE_SIZE * 1.5)
        self.camera = arcade.Camera(1280, 720)
        self.left_pressed = False
        self.right_pressed = False
        self.up_pressed = False
        self.down_pressed = False
        self._load_animations()

    def _load_animations(self):
        # TODO загрузить кадры из assets, sprites, и собрать Animation
        pass

    def on_update(self, delta_time):
        # TODO применить ввод к player, update, и camera
        pass

    def on_draw(self):
        self.clear(color=(10, 10, 15))
        self.camera.use()
        # TODO нарисовать maze, player и темноту с факелом
        pass

    def on_key_press(self, key, modifiers):
        # TODO wasd, стрелки, f для факела, esc для выхода
        pass

    def on_key_release(self, key, modifiers):
        # TODO сбросить флаги движения
        pass