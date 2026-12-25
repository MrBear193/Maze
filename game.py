"""Логика мира: лабиринт, игрок, темнота, камера, сеть, экипировка, сундуки, звук, таймер, выход."""
import random
import math
import arcade
from PIL import Image, ImageDraw

try:
    from sound import SoundBank
except Exception:
    SoundBank = None


TILE_SIZE = 120
PLAYER_SPEED = 200
PLAYER_RADIUS = 16
TORCH_RADIUS = 280
DARK_SIZE = 3000
TEX_SIZE = 1024
STEP_RANGE = 1400
ROUND_TIME = 300

SKINS = {
    "default": (255, 220, 80),
    "ninja":   (96, 100, 118),
    "red":     (220, 60, 60),
    "moss":    (120, 190, 130),
}

ACCESSORIES = {
    "crown":      {"slot": "head",  "color": (255, 215, 0),   "size": 14,
                   "offsets": {"down": (0, 15), "up": (0, 15), "left": (-2, 15), "right": (2, 15)}},
    "beanie":     {"slot": "head",  "color": (206, 54, 58),   "size": 16,
                   "offsets": {"down": (0, 13), "up": (0, 13), "left": (-2, 13), "right": (2, 13)}},
    "hat_wizard": {"slot": "head",  "color": (118, 62, 176),  "size": 20,
                   "offsets": {"down": (0, 16), "up": (0, 16), "left": (-2, 16), "right": (2, 16)}},
    "bracelet":   {"slot": "hands", "color": (255, 200, 50),  "size": 6,
                   "offsets": {"down": (13, -3), "up": (13, -3), "left": (11, -5), "right": (11, -5)}},
    "backpack":   {"slot": "back",  "color": (146, 96, 46),   "size": 16,
                   "offsets": {"down": (0, -7), "up": (0, 7), "left": (7, 0), "right": (-7, 0)}},
    "cape_red":   {"slot": "back",  "color": (176, 34, 44),   "size": 20,
                   "offsets": {"down": (0, -9), "up": (0, 9), "left": (9, 0), "right": (-9, 0)}},
}


def draw_tex(tex, x, y, w, h, alpha=255):
    rect = arcade.rect.XYWH(x, y, w, h)
    fn = getattr(arcade, "draw_texture_rect", None)
    if fn is not None:
        try:
            fn(tex, rect, alpha=alpha)
        except TypeError:
            fn(tex, rect)
    else:
        arcade.draw_texture_rectangle(x, y, w, h, tex, 0, alpha)


def make_darkness(inner, outer, edge_alpha, power=1.8):
    img = Image.new("RGBA", (TEX_SIZE, TEX_SIZE), (0, 0, 0, edge_alpha))
    d = ImageDraw.Draw(img)
    c = TEX_SIZE / 2
    k = TEX_SIZE / DARK_SIZE
    ri, ro = inner * k, outer * k
    for i in range(120, 0, -1):
        t = i / 120
        r = ri + (ro - ri) * t
        a = int(edge_alpha * t ** power)
        d.ellipse([c - r, c - r, c + r, c + r], fill=(0, 0, 0, a))
    if ri > 0:
        d.ellipse([c - ri, c - ri, c + ri, c + ri], fill=(0, 0, 0, 0))
    return arcade.Texture(
        img,
        hit_box_points=[(0, 0), (TEX_SIZE, 0), (TEX_SIZE, TEX_SIZE), (0, TEX_SIZE)],
    )


class Maze:
    def __init__(self, seed, width_tiles, height_tiles):
        self.seed = seed
        self.width = width_tiles
        self.height = height_tiles
        self.grid = []
        self._generate()

    def _generate(self):
        random.seed(self.seed)
        self.grid = [[1] * self.width for _ in range(self.height)]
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
        if x < 0 or x >= self.width or y < 0 or y >= self.height:
            return True
        return self.grid[y][x] == 1

    def center(self, cx, cy):
        return cx * TILE_SIZE + TILE_SIZE / 2, cy * TILE_SIZE + TILE_SIZE / 2

    def _nearest_passage(self, start_x, start_y):
        visited = {(start_x, start_y)}
        queue = [(start_x, start_y)]
        while queue:
            x, y = queue.pop(0)
            if not self.is_wall(x, y):
                return (x, y)
            for dx, dy in [(1, 0), (-1, 0), (0, 1), (0, -1)]:
                nx, ny = x + dx, y + dy
                if 0 <= nx < self.width and 0 <= ny < self.height and (nx, ny) not in visited:
                    visited.add((nx, ny))
                    queue.append((nx, ny))
        return (1, 1)

    def find_spawn_points(self, count):
        perimeter = [
            (0, 0), (self.width - 1, 0),
            (0, self.height - 1), (self.width - 1, self.height - 1),
            (self.width // 2, 0), (self.width // 2, self.height - 1),
            (0, self.height // 2), (self.width - 1, self.height // 2),
        ]
        spawns, used = [], set()
        for px, py in perimeter:
            if len(spawns) >= count:
                break
            found = self._nearest_passage(px, py)
            if found not in used:
                spawns.append(found)
                used.add(found)
        return spawns

    def find_exit(self, spawns):
        dist = [[-1] * self.width for _ in range(self.height)]
        queue = []
        for sx, sy in spawns:
            dist[sy][sx] = 0
            queue.append((sx, sy))
        farthest, max_dist = spawns[0], 0
        while queue:
            x, y = queue.pop(0)
            if dist[y][x] > max_dist:
                max_dist, farthest = dist[y][x], (x, y)
            for dx, dy in [(1, 0), (-1, 0), (0, 1), (0, -1)]:
                nx, ny = x + dx, y + dy
                if not self.is_wall(nx, ny) and dist[ny][nx] == -1:
                    dist[ny][nx] = dist[y][x] + 1
                    queue.append((nx, ny))
        return farthest

    def dead_ends(self):
        spots = []
        for y in range(1, self.height - 1):
            for x in range(1, self.width - 1):
                if self.grid[y][x] == 0:
                    n = 0
                    for dx, dy in [(1, 0), (-1, 0), (0, 1), (0, -1)]:
                        if not self.is_wall(x + dx, y + dy):
                            n += 1
                    if n == 1:
                        spots.append((x, y))
        return spots

    def build_walls(self):
        walls = arcade.SpriteList()
        for y in range(self.height):
            for x in range(self.width):
                if self.grid[y][x] == 1:
                    s = arcade.SpriteSolidColor(TILE_SIZE, TILE_SIZE, color=(60, 60, 70))
                    s.position = self.center(x, y)
                    walls.append(s)
        return walls


class Player(arcade.SpriteSolidColor):
    def __init__(self, x, y, skin="default"):
        super().__init__(PLAYER_RADIUS * 2, PLAYER_RADIUS * 2, SKINS[skin])
        self.position = (x, y)
        self.skin_name = skin
        self.equipped = {"head": None, "hands": None, "back": None}
        self.torch_on = True
        self.facing = "down"
        self.escaped = False

    def set_skin(self, name):
        if name in SKINS:
            self.skin_name = name
            self.color = SKINS[name]

    def equip(self, name):
        if name in ACCESSORIES:
            self.equipped[ACCESSORIES[name]["slot"]] = name

    def unequip(self, slot):
        self.equipped[slot] = None

    def draw_body(self):
        cx, cy = self.center_x, self.center_y
        f = self.facing

        back = self.equipped["back"]
        if back:
            a = ACCESSORIES[back]
            dx, dy = a["offsets"][f]
            arcade.draw_rect_filled(
                arcade.rect.XYWH(cx + dx, cy + dy, a["size"], a["size"]), color=a["color"])

        arcade.draw_rect_filled(
            arcade.rect.XYWH(cx, cy, PLAYER_RADIUS * 2, PLAYER_RADIUS * 2), color=self.color)

        hands = self.equipped["hands"]
        if hands:
            a = ACCESSORIES[hands]
            dx, dy = a["offsets"][f]
            r = a["size"] / 2
            arcade.draw_circle_filled(cx + dx, cy + dy, r, a["color"])
            arcade.draw_circle_filled(cx - dx, cy + dy, r, a["color"])

        head = self.equipped["head"]
        if head:
            a = ACCESSORIES[head]
            dx, dy = a["offsets"][f]
            arcade.draw_rect_filled(
                arcade.rect.XYWH(cx + dx, cy + dy, a["size"], 6), color=a["color"])


class GameView(arcade.View):
    def __init__(self, seed=42, width_tiles=41, height_tiles=41, net=None, is_host=True):
        super().__init__()
        self.net = net
        self.is_host = is_host
        self.my_id = 1 if is_host else 2

        self.maze = Maze(seed, width_tiles, height_tiles)
        self.world_width = width_tiles * TILE_SIZE
        self.world_height = height_tiles * TILE_SIZE
        self.wall_list = self.maze.build_walls()

        # сундуки в тупиках, со стабильными id (одинаковыми у хоста и клиента)
        spots = self.maze.dead_ends()
        random.shuffle(spots)
        self.chests_total = min(6, len(spots))
        self.opened_ids = set()
        self.chest_by_id = {}
        self.chest_list = arcade.SpriteList()
        for i, (cx, cy) in enumerate(spots[:self.chests_total]):
            s = arcade.SpriteSolidColor(28, 22, color=(150, 108, 24))
            s.position = self.maze.center(cx, cy)
            s.chest_id = i
            self.chest_list.append(s)
            self.chest_by_id[i] = s

        spawns = self.maze.find_spawn_points(2)
        self.players = {
            1: Player(*self.maze.center(*spawns[0])),
            2: Player(*self.maze.center(*spawns[1]), skin="ninja"),
        }
        self.player = self.players[self.my_id]

        self.engines = {}
        for pid, p in self.players.items():
            self.engines[pid] = arcade.PhysicsEngineSimple(p, self.wall_list)

        exit_cell = self.maze.find_exit(spawns)
        self.exit_pos = self.maze.center(*exit_cell)
        self.exit_sprite = arcade.SpriteSolidColor(48, 48, color=(90, 240, 160))
        self.exit_sprite.position = self.exit_pos
        self.exit_list = arcade.SpriteList()
        self.exit_list.append(self.exit_sprite)

        self.camera = arcade.Camera2D()
        self.keys = {k: False for k in ("up", "down", "left", "right", "w", "s", "a", "d")}

        self.inputs = {1: (0, 0), 2: (0, 0)}
        self.snap = {}
        self.net_timer = 0.0

        self.sfx = SoundBank() if SoundBank is not None else None
        self.torch_handle = None
        self.step_loops = {pid: None for pid in self.players}
        self.prev_pos = {pid: (p.center_x, p.center_y) for pid, p in self.players.items()}

        self.dark_on = make_darkness(TORCH_RADIUS * 0.3, TORCH_RADIUS, 232)
        self.dark_off = make_darkness(0, 12, 250)
        self.glow = arcade.make_soft_circle_texture(
            TORCH_RADIUS * 2, (255, 150, 50, 255), center_alpha=120, outer_alpha=0)

        self.time_left = ROUND_TIME
        self.state = "PLAY"
        self.result_text = ""

    # ---------- сеть ----------
    def _read_dir(self):
        dx = dy = 0
        if self.keys["up"] or self.keys["w"]:
            dy += 1
        if self.keys["down"] or self.keys["s"]:
            dy -= 1
        if self.keys["left"] or self.keys["a"]:
            dx -= 1
        if self.keys["right"] or self.keys["d"]:
            dx += 1
        return dx, dy

    def _move(self, pid, dx, dy, dt):
        p = self.players[pid]
        if p.escaped:
            dx = dy = 0
        if dx or dy:
            length = (dx * dx + dy * dy) ** 0.5
            p.change_x = dx / length * PLAYER_SPEED * dt
            p.change_y = dy / length * PLAYER_SPEED * dt
            if abs(dy) >= abs(dx):
                p.facing = "up" if dy > 0 else "down"
            else:
                p.facing = "right" if dx > 0 else "left"
        else:
            p.change_x = p.change_y = 0
        self.engines[pid].update()

    def _remove_chest(self, cid):
        chest = self.chest_by_id.pop(cid, None)
        if chest is None:
            return
        cx, cy = chest.center_x, chest.center_y
        chest.remove_from_sprite_lists()
        self.opened_ids.add(cid)
        if self.sfx:
            self.sfx.play_at("chest", cx, cy, self.player.center_x, self.player.center_y,
                             max_dist=2200, base=0.9)

    def _net(self, dt):
        if not self.net:
            return
        pkt = self.net.get_packet(block=False)
        while pkt:
            kind, data, _ = pkt
            if self.is_host and kind == "INPUT":
                self.inputs[2] = tuple(data.get("d", (0, 0)))
                self.players[2].torch_on = bool(data.get("t", True))
            if not self.is_host and kind == "SNAP":
                self.snap = data
                for key, info in data.get("p", {}).items():
                    pid = int(key)
                    if pid == self.my_id:
                        continue
                    p = self.players[pid]
                    tx, ty, facing, torch = info
                    p.center_x += (tx - p.center_x) * min(1.0, dt * 12)
                    p.center_y += (ty - p.center_y) * min(1.0, dt * 12)
                    p.facing = facing
                    p.torch_on = bool(torch)
                for cid in data.get("c", []):
                    if cid not in self.opened_ids:
                        self._remove_chest(cid)
                for key, val in data.get("e", {}).items():
                    self.players[int(key)].escaped = bool(val)
                self.time_left = data.get("tl", self.time_left)
                st = data.get("st")
                if st and st != self.state:
                    self.state = st
                    self._set_result()
                me = data.get("p", {}).get(str(self.my_id))
                if me and abs(self.player.center_x - me[0]) + abs(self.player.center_y - me[1]) > 60:
                    self.player.center_x, self.player.center_y = me[0], me[1]
            pkt = self.net.get_packet(block=False)

        self.net_timer += dt
        if self.net_timer < 0.05:
            return
        self.net_timer = 0.0
        if self.is_host:
            payload = {
                "p": {pid: [round(p.center_x, 1), round(p.center_y, 1), p.facing, p.torch_on]
                      for pid, p in self.players.items()},
                "c": sorted(self.opened_ids),
                "e": {pid: p.escaped for pid, p in self.players.items()},
                "tl": self.time_left,
                "st": self.state,
            }
            self.net.send("SNAP", payload)
        else:
            d = (0, 0) if self.player.escaped else self._read_dir()
            self.net.send("INPUT", {"d": list(d), "t": self.player.torch_on})

    def _set_result(self):
        if self.state == "WIN":
            self.result_text = (f"ВСЕ ВЫШЛИ!\nСундуки: {len(self.opened_ids)}/{self.chests_total}\n"
                                f"Время: {ROUND_TIME - int(self.time_left)}с")
        elif self.state == "LOSE":
            self.result_text = f"ВРЕМЯ ВЫШЛО\nСундуки: {len(self.opened_ids)}/{self.chests_total}"

    # ---------- звук ----------
    def _step_vol_pan(self, pid, pl):
        if pid == self.my_id:
            return 0.5, 0.0
        dx = pl.center_x - self.player.center_x
        dy = pl.center_y - self.player.center_y
        dist = math.hypot(dx, dy)
        if dist > STEP_RANGE:
            return 0.0, 0.0
        return (1 - dist / STEP_RANGE) * 0.7, max(-1.0, min(1.0, dx / 400))

    def _steps(self, dt):
        if self.sfx is None:
            return
        for pid, pl in self.players.items():
            px, py = self.prev_pos[pid]
            moved = math.hypot(pl.center_x - px, pl.center_y - py)
            self.prev_pos[pid] = (pl.center_x, pl.center_y)
            moving = moved >= 0.5
            handle = self.step_loops[pid]
            if moving and handle is None:
                vol, pan = self._step_vol_pan(pid, pl)
                self.step_loops[pid] = self.sfx.start_loop("step", vol, pan)
            elif moving and handle is not None:
                vol, pan = self._step_vol_pan(pid, pl)
                self.sfx.set_loop(handle, vol, pan)
            elif not moving and handle is not None:
                self.sfx.stop_loop(handle)
                self.step_loops[pid] = None

    def _torch_sound(self):
        if self.sfx is None:
            return
        if self.player.torch_on and self.torch_handle is None:
            self.torch_handle = self.sfx.start_loop("torch", 0.3)
        if not self.player.torch_on and self.torch_handle is not None:
            self.sfx.stop_loop(self.torch_handle)
            self.torch_handle = None

    # ---------- цикл ----------
    def on_update(self, delta_time):
        dt = delta_time
        self._net(dt)
        if self.state != "PLAY":
            return

        if self.is_host:
            self.inputs[1] = self._read_dir()
            for pid in (1, 2):
                self._move(pid, *self.inputs[pid], dt)
            # хост засчитывает сундуки и выход для всех
            for pid, p in self.players.items():
                if p.escaped:
                    continue
                for chest in arcade.check_for_collision_with_list(p, self.chest_list):
                    self._remove_chest(chest.chest_id)
                if arcade.check_for_collision(p, self.exit_sprite):
                    p.escaped = True
            self.time_left -= dt
            if self.time_left <= 0:
                self.time_left = 0
                self.state = "LOSE"
                self._set_result()
            elif self.player.escaped and (not self.net or all(q.escaped for q in self.players.values())):
                self.state = "WIN"
                self._set_result()
        else:
            self._move(self.my_id, *self._read_dir(), dt)

        # камера: если вышел — наблюдаем за остальными
        focus = self.player
        if self.player.escaped:
            for pid, q in self.players.items():
                if pid != self.my_id and not q.escaped:
                    focus = q
                    break
        half_w = self.window.width / 2
        half_h = self.window.height / 2
        tx = max(half_w, min(focus.center_x, self.world_width - half_w))
        ty = max(half_h, min(focus.center_y, self.world_height - half_h))
        cx, cy = self.camera.position
        self.camera.position = (cx + (tx - cx) * 0.15, cy + (ty - cy) * 0.15)

        self._steps(dt)
        self._torch_sound()

    def on_key_press(self, key, modifiers):
        if self.state != "PLAY":
            if key == arcade.key.ENTER:
                self.__init__(seed=42, net=self.net, is_host=self.is_host)
            if key == arcade.key.ESCAPE:
                arcade.close_window()
            return
        if key in (arcade.key.UP, arcade.key.W):
            self.keys["up"] = self.keys["w"] = True
        if key in (arcade.key.DOWN, arcade.key.S):
            self.keys["down"] = self.keys["s"] = True
        if key in (arcade.key.LEFT, arcade.key.A):
            self.keys["left"] = self.keys["a"] = True
        if key in (arcade.key.RIGHT, arcade.key.D):
            self.keys["right"] = self.keys["d"] = True
        if key == arcade.key.F:
            self.player.torch_on = not self.player.torch_on
        if key == arcade.key.T and self.sfx:
            self.sfx.play("step", 1.0)
        if key == arcade.key.KEY_1:
            self.player.equip("crown")
        if key == arcade.key.KEY_2:
            self.player.equip("beanie")
        if key == arcade.key.KEY_3:
            self.player.equip("hat_wizard")
        if key == arcade.key.KEY_4:
            self.player.equip("bracelet")
        if key == arcade.key.KEY_5:
            self.player.equip("backpack")
        if key == arcade.key.KEY_6:
            self.player.equip("cape_red")
        if key == arcade.key.KEY_0:
            for slot in ("head", "hands", "back"):
                self.player.unequip(slot)
        if key == arcade.key.Z:
            names = list(SKINS)
            i = names.index(self.player.skin_name)
            self.player.set_skin(names[(i + 1) % len(names)])
        if key == arcade.key.ESCAPE:
            arcade.close_window()

    def on_key_release(self, key, modifiers):
        if key in (arcade.key.UP, arcade.key.W):
            self.keys["up"] = self.keys["w"] = False
        if key in (arcade.key.DOWN, arcade.key.S):
            self.keys["down"] = self.keys["s"] = False
        if key in (arcade.key.LEFT, arcade.key.A):
            self.keys["left"] = self.keys["a"] = False
        if key in (arcade.key.RIGHT, arcade.key.D):
            self.keys["right"] = self.keys["d"] = False

    def _draw_exit_compass(self):
        # компас к выходу только после всех сундуков
        if self.chests_total == 0 or len(self.opened_ids) < self.chests_total:
            return
        if self.state != "PLAY" or self.player.escaped:
            return
        dx = self.exit_pos[0] - self.player.center_x
        dy = self.exit_pos[1] - self.player.center_y
        dist = math.hypot(dx, dy)
        if dist < 1:
            return
        dx /= dist
        dy /= dist
        cx, cy = self.window.width / 2, self.window.height / 2
        ax, ay = cx + dx * 140, cy + dy * 140
        ang = math.atan2(dy, dx)
        s = 14
        col = (90, 240, 160)
        arcade.draw_triangle_filled(
            ax + math.cos(ang) * s, ay + math.sin(ang) * s,
            ax + math.cos(ang + 2.6) * s * 0.6, ay + math.sin(ang + 2.6) * s * 0.6,
            ax + math.cos(ang - 2.6) * s * 0.6, ay + math.sin(ang - 2.6) * s * 0.6,
            col)

    def on_draw(self):
        self.clear(color=(10, 10, 15))
        self.camera.use()
        p = self.player

        arcade.draw_rect_filled(
            arcade.rect.XYWH(self.world_width / 2, self.world_height / 2,
                             self.world_width, self.world_height),
            color=(24, 25, 34))

        self.chest_list.draw()
        self.exit_list.draw()

        for pl in self.players.values():
            pl.draw_body()

        self.wall_list.draw()

        dark = self.dark_on if p.torch_on else self.dark_off
        draw_tex(dark, p.center_x, p.center_y, DARK_SIZE, DARK_SIZE)

        for pid, pl in self.players.items():
            if pid != self.my_id and pl.torch_on:
                draw_tex(self.glow, pl.center_x, pl.center_y,
                         TORCH_RADIUS * 2, TORCH_RADIUS * 2, 190)
        if p.torch_on:
            draw_tex(self.glow, p.center_x, p.center_y,
                     TORCH_RADIUS * 2, TORCH_RADIUS * 2, 170)

        self.window.default_camera.use()
        self._draw_exit_compass()

        state = "ВКЛ" if p.torch_on else "ВЫКЛ"
        role = "ХОСТ" if self.is_host else "КЛИЕНТ"
        arcade.draw_text(f"{role} · игрок {self.my_id} · факел {state} (F)",
                         10, self.window.height - 30, (255, 200, 100), 15)
        eq = self.player.equipped
        arcade.draw_text(f"скин: {self.player.skin_name}(Z)   голова: {eq['head'] or '—'}   "
                         f"руки: {eq['hands'] or '—'}   спина: {eq['back'] or '—'}",
                         10, self.window.height - 52, (150, 150, 160), 13)
        arcade.draw_text(f"сундуки: {len(self.opened_ids)}/{self.chests_total}",
                         10, self.window.height - 74, (255, 200, 70), 14)
        t = int(self.time_left)
        arcade.draw_text(f"время: {t // 60}:{t % 60:02d}",
                         10, self.window.height - 96, (200, 200, 200), 14)
        arcade.draw_text("1-6 экипировка · 0 снять · Z скин · T тест звука · ESC выход",
                         10, self.window.height - 118, (120, 124, 145), 12)
        if self.player.escaped and self.state == "PLAY":
            arcade.draw_text("ТЫ ВЫШЕЛ — наблюдаешь за остальными",
                             self.window.width / 2, 40, (90, 240, 160), 16, anchor_x="center")

        if self.state != "PLAY":
            arcade.draw_rect_filled(
                arcade.rect.XYWH(self.window.width / 2, self.window.height / 2,
                                 self.window.width, self.window.height),
                color=(0, 0, 0, 200))
            color = (90, 240, 160) if self.state == "WIN" else (255, 80, 80)
            arcade.draw_text(self.result_text,
                             self.window.width / 2, self.window.height / 2 + 40,
                             color, 24, anchor_x="center")
            arcade.draw_text("ENTER — играть снова\nESC — выход",
                             self.window.width / 2, self.window.height / 2 - 40,
                             (200, 200, 200), 18, anchor_x="center") 