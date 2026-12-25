"""main.py - Точка входа и диспетчер сцен"""
import arcade
import sys
import argparse
import warnings
from dotenv import load_dotenv

warnings.filterwarnings("ignore", category=UserWarning, module="arcade.exceptions")
load_dotenv()

from net import NetHost, NetClient
from game import GameView

SCREEN_WIDTH = 1280
SCREEN_HEIGHT = 720


def parse_args():
    parser = argparse.ArgumentParser(description="Echo Run")
    parser.add_argument("--host", action="store_true", help="Запустить как хост")
    parser.add_argument("--client", action="store_true", help="Запустить как клиент")
    parser.add_argument("--code", type=str, default="FAFS34", help="Код комнаты")
    return parser.parse_args()


class EchoRunApp(arcade.Window):
    def __init__(self, mode: str, code: str):
        if len(code) != 6 or not code.isalnum():
            print("❌ Код должен быть 6 символов (буквы и цифры)")
            sys.exit(1)

        super().__init__(SCREEN_WIDTH, SCREEN_HEIGHT, f"Echo Run [{mode.upper()}]", resizable=False)
        arcade.set_background_color((10, 10, 15))

        self.mode = mode
        self.net = None
        self.scene = "LOBBY"
        self.game_view = None

        if mode == "host":
            self.net = NetHost(code)
            self.net.start()
        elif mode == "client":
            self.net = NetClient(code)
            self.net.join()
        else:
            print("Неизвестный режим. Используй --host или --client")
            sys.exit(1)

    def on_update(self, delta_time: float):
        if self.scene == "LOBBY":
            if self.net:
                self.net.handle_input()
        elif self.scene == "GAME":
            if self.game_view:
                self.game_view.on_update(delta_time)

    def on_draw(self):
        self.clear()

        if self.scene == "LOBBY":
            arcade.draw_text("СЕТЬ АКТИВНА", SCREEN_WIDTH/2, SCREEN_HEIGHT/2 + 40, (255, 255, 255), 24, anchor_x="center")

            if isinstance(self.net, NetHost):
                arcade.draw_text(f"Код комнаты: {self.net.room_code}", SCREEN_WIDTH/2, SCREEN_HEIGHT/2, (0, 255, 0), 20, anchor_x="center")
                arcade.draw_text(f"Клиентов: {len(self.net.clients)}", SCREEN_WIDTH/2, SCREEN_HEIGHT/2 - 30, (0, 255, 0), 20, anchor_x="center")
                arcade.draw_text(f"Пинг: {self.net.get_ping():.0f} мс", SCREEN_WIDTH/2, SCREEN_HEIGHT/2 - 60, (200, 200, 200), 16, anchor_x="center")

            elif isinstance(self.net, NetClient):
                status = "Подключено!" if self.net.joined else "Поиск хоста..."
                arcade.draw_text(status, SCREEN_WIDTH/2, SCREEN_HEIGHT/2, (0, 255, 0), 20, anchor_x="center")
                arcade.draw_text(f"Пинг: {self.net.get_ping():.0f} мс", SCREEN_WIDTH/2, SCREEN_HEIGHT/2 - 30, (200, 200, 200), 16, anchor_x="center")

            arcade.draw_text("Нажми ПРОБЕЛ, чтобы начать", SCREEN_WIDTH/2, SCREEN_HEIGHT/2 - 100, (255, 255, 0), 16, anchor_x="center")

        elif self.scene == "GAME":
            if self.game_view:
                self.game_view.on_draw()

    def on_key_press(self, key: int, modifiers: int):
        if self.scene == "GAME" and self.game_view:
            self.game_view.on_key_press(key, modifiers)
            return

        if key == arcade.key.ESCAPE:
            self.on_close()

        if self.scene == "LOBBY" and key == arcade.key.SPACE:
            print("🚀 Запуск игры...")
            self.scene = "GAME"
            seed = sum(ord(c) for c in self.net.room_code)
            self.game_view = GameView(seed=seed, width_tiles=41, height_tiles=41,
                                      net=self.net, is_host=(self.mode == "host"))

    def on_key_release(self, key: int, modifiers: int):
        if self.scene == "GAME" and self.game_view:
            self.game_view.on_key_release(key, modifiers)

    def on_close(self):
        if self.net:
            self.net.disconnect()
        super().on_close()


def main():
    args = parse_args()

    if args.host:
        mode = "host"
    elif args.client:
        mode = "client"
    else:
        print("Используй: python main.py --host --code FAFS34")
        print("       или: python main.py --client --code FAFS34")
        sys.exit(1)

    app = EchoRunApp(mode, args.code)
    arcade.run()


if __name__ == "__main__":
    main()