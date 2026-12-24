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
        # бэктрекинг, детерминированно по seed, только НЕЧЕТНЫЕ РАЗМЕРЫ!!!
        random.seed(self.seed)
        self.grid = [[1 for _ in range(self.width)] for _ in range(self.height)]

        # стартуем из (1, 1)
        self.grid[1][1] = 0
        stack = [(1, 1)]
        directions = [(0, -2), (0, 2), (-2, 0), (2, 0)]

        while stack:
            cx, cy = stack[-1]
            random.shuffle(directions)
            moved = False

            for dx, dy in directions:
                nx, ny = cx + dx, cy + dy
                if 0 < nx < self.width - 1 and 0 < ny < self.height - 1 and self.grid[ny][nx] == 1:
                    self.grid[cy + dy // 2][cx + dx // 2] = 0
                    self.grid[ny][nx] = 0
                    stack.append((nx, ny))
                    moved = True
                    break

            if not moved:
                stack.pop()

    def is_wall(self, x, y):
        # проверка границ, выход за карту считаем стеной
        if x < 0 or x >= self.width or y < 0 or y >= self.height:
            return True
        return self.grid[y][x] == 1

    def _nearest_passage(self, start_x, start_y):
        """BFS от точки, возвращает ближайший проход (для спавна на стене)"""
        visited = set()
        queue = [(start_x, start_y)]
        visited.add((start_x, start_y))

        while queue:
            x, y = queue.pop(0)
            if not self.is_wall(x, y):
                return (x, y)
            for dx, dy in [(1, 0), (-1, 0), (0, 1), (0, -1)]:
                nx, ny = x + dx, y + dy
                if 0 <= nx < self.width and 0 <= ny < self.height and (nx, ny) not in visited:
                    visited.add((nx, ny))
                    queue.append((nx, ny))
        return None

    def find_spawn_points(self, count):
        """Находит точки спавна по периметру карты (до 8 точек)."""
        perimeter = [
            (0, 0),                                    # верхний левый
            (self.width - 1, 0),                       # верхний правый
            (0, self.height - 1),                      # нижний левый
            (self.width - 1, self.height - 1),         # нижний правый
            (self.width // 2, 0),                      # середина верха
            (self.width // 2, self.height - 1),        # середина низа
            (0, self.height // 2),                     # середина лева
            (self.width - 1, self.height // 2),        # середина права
        ]

        spawns = []
        used = set()
        for px, py in perimeter:
            if len(spawns) >= count:
                break
            found = self._nearest_passage(px, py)
            if found and found not in used:
                spawns.append(found)
                used.add(found)

        return spawns

    def find_exit(self, spawns):
        """
        Находит клетку, максимально удаленную от ВСЕХ точек спавна (Multi-source BFS).
        Это гарантирует, что выход будет в самом глубоком углу лабиринта 
        относительно всех игроков, а не просто относительно центра.
        """
        if not spawns:
            spawns = [(self.width // 2, self.height // 2)]
            
        dist = [[-1] * self.width for _ in range(self.height)]
        queue = []
        
        # Инициализируем очередь всеми спавнами одновременно (волна стартует отовсюду)
        for sx, sy in spawns:
            dist[sy][sx] = 0
            queue.append((sx, sy))
            
        max_dist = 0
        farthest = (self.width // 2, self.height // 2) # запасной вариант
        
        while queue:
            x, y = queue.pop(0)
            
            # Постоянно обновляем самую дальнюю точку, до которой дошла волна
            if dist[y][x] >= max_dist:
                max_dist = dist[y][x]
                farthest = (x, y)
                
            for dx, dy in [(1, 0), (-1, 0), (0, 1), (0, -1)]:
                nx, ny = x + dx, y + dy
                if 0 <= nx < self.width and 0 <= ny < self.height and dist[ny][nx] == -1 and not self.is_wall(nx, ny):
                    dist[ny][nx] = dist[y][x] + 1
                    queue.append((nx, ny))
                    
        return farthest

    def draw(self):
        # отрисовка стен и пола, только видимые тайлы
        for y in range(self.height):
            for x in range(self.width):
                color = (60, 60, 70) if self.grid[y][x] == 1 else (20, 20, 25)
                arcade.draw_rectangle_filled(
                    x * TILE_SIZE + TILE_SIZE / 2,
                    y * TILE_SIZE + TILE_SIZE / 2,
                    TILE_SIZE, TILE_SIZE,
                    color=color
                )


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