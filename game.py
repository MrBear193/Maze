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
        """Находит точки спавна по периметру карты"""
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
        if not spawns:
            spawns = [(self.width // 2, self.height // 2)]
            
        dist = [[-1] * self.width for _ in range(self.height)]
        queue = []
        
        for sx, sy in spawns:
            dist[sy][sx] = 0
            queue.append((sx, sy))
            
        max_dist = 0
        farthest = (self.width // 2, self.height // 2)
        
        while queue:
            x, y = queue.pop(0)
            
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

    def move(self, dx, dy, maze, dt):
        """Движение с раздельными коллизиями"""
        if dx == 0 and dy == 0:
            self.set_animation("idle")
            return

        self.set_animation("walk")

        # Нормализация диагонали
        length = (dx * dx + dy * dy) ** 0.5
        if length > 0:
            dx = (dx / length) * PLAYER_SPEED * dt
            dy = (dy / length) * PLAYER_SPEED * dt

        # Движение по оси X и проверка коллизий
        new_x = self.x + dx
        if not self._check_collision(new_x, self.y, maze):
            self.x = new_x

        # Движение по оси Y и проверка коллизий
        new_y = self.y + dy
        if not self._check_collision(self.x, new_y, maze):
            self.y = new_y
    
    def _check_collision(self, x, y, maze):

        r = self.radius
        # Квадрат хитбоксов
        points = [
            (x - r, y - r),  # верхний левый
            (x + r, y - r),  # верхний правый
            (x - r, y + r),  # нижний левый
            (x + r, y + r)   # нижний правый
        ]
        
        for px, py in points:
            tx = int(px // TILE_SIZE)
            ty = int(py // TILE_SIZE)
            if maze.is_wall(tx, ty):
                return True  # 
                
        return False
    
    def update(self, dt, maze, keys):
        """update :/"""
        dx = 0.0
        dy = 0.0

        if keys.get("up", False) or keys.get("w", False):
            dy += 1
            self.facing = "up"
        if keys.get("down", False) or keys.get("s", False):
            dy -= 1
            self.facing = "down"
        if keys.get("left", False) or keys.get("a", False):
            dx -= 1
            self.facing = "left"
        if keys.get("right", False) or keys.get("d", False):
            dx += 1
            self.facing = "right"

        self.move(dx, dy, maze, dt)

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
        """Временная отрисовка TODO: Поменять"""
        arcade.draw_circle_filled(self.x, self.y, self.radius, arcade.color.YELLOW)
        
        if self.torch_on:
            for r, alpha in [(TORCH_RADIUS, 30), (TORCH_RADIUS * 0.7, 50), (TORCH_RADIUS * 0.4, 80)]:
                arcade.draw_circle_filled(self.x, self.y, r, (255, 150, 50, alpha))

class GameView(arcade.View):
    """Игровой вид"""

    def __init__(self, seed=42, width_tiles=41, height_tiles=41, net=None):
        super().__init__()
        self.net = net  # Для мультиплеера
        self.maze = Maze(seed, width_tiles, height_tiles)
        self.world_width = width_tiles * TILE_SIZE
        self.world_height = height_tiles * TILE_SIZE
        
        # Спавн игрока в первой найденной точке
        spawns = self.maze.find_spawn_points(1)
        spawn_x, spawn_y = spawns[0]
        self.player = Player(spawn_x * TILE_SIZE + TILE_SIZE / 2, spawn_y * TILE_SIZE + TILE_SIZE / 2)
        
        self.camera = arcade.Camera2D()
        self.keys = {
            "up": False, "down": False, "left": False, "right": False,
            "w": False, "s": False, "a": False, "d": False
        }
        self._load_animations()

    def _load_animations(self):
        # TODO загрузить кадры из assets, sprites, и собрать Animation
        pass

    def on_update(self, delta_time):
        # Игрок
        self.player.update(delta_time, self.maze, self.keys)
        
        target_x = self.player.x - self.window.width / 2
        target_y = self.player.y - self.window.height / 2
        
        target_x = max(0, min(target_x, self.world_width - self.window.width))
        target_y = max(0, min(target_y, self.world_height - self.window.height))
        
        self.camera.position = (target_x, target_y)

    def on_key_press(self, key, modifiers):
        if key in (arcade.key.UP, arcade.key.W):
            self.keys["up"] = True
            self.keys["w"] = True
        if key in (arcade.key.DOWN, arcade.key.S):
            self.keys["down"] = True
            self.keys["s"] = True
        if key in (arcade.key.LEFT, arcade.key.A):
            self.keys["left"] = True
            self.keys["a"] = True
        if key in (arcade.key.RIGHT, arcade.key.D):
            self.keys["right"] = True
            self.keys["d"] = True
            
        if key == arcade.key.F:
            self.player.toggle_torch()
        if key == arcade.key.ESCAPE:
            arcade.close_window()

    def on_key_release(self, key, modifiers):
        if key in (arcade.key.UP, arcade.key.W):
            self.keys["up"] = False
            self.keys["w"] = False
        if key in (arcade.key.DOWN, arcade.key.S):
            self.keys["down"] = False
            self.keys["s"] = False
        if key in (arcade.key.LEFT, arcade.key.A):
            self.keys["left"] = False
            self.keys["a"] = False
        if key in (arcade.key.RIGHT, arcade.key.D):
            self.keys["right"] = False
            self.keys["d"] = False
    
    def on_draw(self):
        self.clear(color=(10, 10, 15))
        self.camera.use()
        
        self.maze.draw()
        self.player.draw()
        
        # TODO: темнота позже