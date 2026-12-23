"""net.py - Сетевой слой: 
MQTT, UDP, шифрование, очереди + ПИНГ."""
import socket
import time
import threading
import queue
import json
import struct
import requests
import paho.mqtt.client as mqtt

import crypto

MQTT_BROKER = "broker.hivemq.com"
MQTT_PORT = 1883
KEEP_ALIVE_SEC = 15
PING_INTERVAL_SEC = 2.0


class NetBase:
    def __init__(self, room_code: str):
        self.room_code = room_code.upper()
        self.key = crypto.derive_room_key(self.room_code)
        self.box = crypto.make_box(self.key)
        self.topic_room = f"echo-run/room/{self.room_code}"
        
        self.udp = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.udp.bind(("0.0.0.0", 0))
        self.local_port = self.udp.getsockname()[1]
        
        self.mqtt = mqtt.Client()
        self.mqtt.on_connect = self._on_mqtt_connect
        self.mqtt.on_message = self._on_mqtt_message
        
        self.in_queue = queue.Queue()
        self._running = False
        self.remote_addr = None
        
        self._recv_thread = None
        self._keepalive_thread = None
        self._ping_thread = None
        
        self._local_ip_cache = None
        self._wan_ip_cache = None
        
        self.ping_ms = 0.0
        self._ping_history = []

    def _get_local_ip(self) -> str:
        if self._local_ip_cache: return self._local_ip_cache
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.settimeout(0.5)
            s.connect(("8.8.8.8", 80))
            ip = s.getsockname()[0]
            s.close()
            self._local_ip_cache = ip
            return ip
        except Exception:
            self._local_ip_cache = "127.0.0.1"
            return "127.0.0.1"

    def _get_wan_ip(self) -> str:
        if self._wan_ip_cache: return self._wan_ip_cache
        try:
            ip = requests.get("https://api.ipify.org", timeout=3).text
            self._wan_ip_cache = ip
            return ip
        except Exception:
            return self._get_local_ip()

    def _on_mqtt_connect(self, client, userdata, flags, rc):
        self.mqtt.subscribe(f"{self.topic_room}/+")
        self._publish_address()

    def _publish_address(self):
        payload = json.dumps({"local_ip": self._get_local_ip(), "wan_ip": self._get_wan_ip(), "port": self.local_port})
        self.mqtt.publish(f"{self.topic_room}/peer", payload, retain=True)

    def _choose_address(self, peer_data: dict) -> tuple:
        if self._get_wan_ip() == peer_data.get("wan_ip") and peer_data.get("local_ip"):
            return (peer_data["local_ip"], peer_data["port"])
        return (peer_data["wan_ip"], peer_data["port"])

    def _on_mqtt_message(self, client, userdata, msg):
        if msg.topic.endswith("/peer"):
            try:
                data = json.loads(msg.payload)
                if data["port"] == self.local_port: return
                
                self.remote_addr = self._choose_address(data)
                self.udp.sendto(b"PING" + struct.pack(">d", time.time()), self.remote_addr)
                
                if isinstance(self, NetClient) and not self.joined:
                    self.send("JOIN", {})
            except Exception:
                pass

    def _udp_recv_loop(self):
        while self._running:
            try:
                self.udp.settimeout(1.0)
                raw_data, addr = self.udp.recvfrom(4096)
                
                if raw_data.startswith(b"PING"):
                    self.remote_addr = addr
                    self.udp.sendto(b"PONG" + raw_data[4:], addr)
                    continue
                
                elif raw_data.startswith(b"PONG"):
                    try:
                        sent_time = struct.unpack(">d", raw_data[4:])[0]
                        rtt = (time.time() - sent_time) * 1000  # в миллисекундах
                        self._ping_history.append(rtt)
                        if len(self._ping_history) > 10:
                            self._ping_history.pop(0)
                        self.ping_ms = sum(self._ping_history) / len(self._ping_history)
                    except Exception:
                        pass
                    continue
                
                elif raw_data == b"KEEP_ALIVE":
                    continue
                
                result = crypto.unpack(raw_bytes=raw_data, box=self.box)
                if result:
                    msg_type, payload = result
                    self.in_queue.put((msg_type, payload, addr))
            
            except (socket.timeout, ConnectionResetError):
                continue
            except Exception as e:
                if self._running:
                    print(f"[NET] Ошибка UDP: {e}")

    def _keep_alive_loop(self):
        while self._running:
            time.sleep(KEEP_ALIVE_SEC)
            if self.remote_addr:
                self.send_raw(b"KEEP_ALIVE")

    def _ping_loop(self):
        while self._running:
            time.sleep(PING_INTERVAL_SEC)
            if self.remote_addr:
                timestamp = struct.pack(">d", time.time())
                self.send_raw(b"PING" + timestamp)

    def send(self, msg_type: str, payload: dict, addr: tuple = None):
        target = addr or self.remote_addr
        if not target: return
        self.send_raw(crypto.pack(msg_type, payload, self.box), target)

    def send_raw(self, data: bytes, addr: tuple = None):
        target = addr or self.remote_addr
        if target:
            try:
                self.udp.sendto(data, target)
            except Exception:
                pass

    def get_packet(self, block: bool = False, timeout: float = 0.1):
        try:
            return self.in_queue.get(block=block, timeout=timeout)
        except queue.Empty:
            return None

    def get_ping(self) -> float:
        return self.ping_ms

    def disconnect(self):
        self._running = False
        try:
            self.mqtt.publish(f"{self.topic_room}/peer", "", retain=True)
        except Exception: pass
        
        for t in (self._recv_thread, self._keepalive_thread, self._ping_thread):
            if t: t.join(timeout=1)
        try: self.mqtt.disconnect()
        except: pass
        self.udp.close()


class NetHost(NetBase):
    def __init__(self, room_code: str):
        super().__init__(room_code)
        self.clients = {}

    def start(self):
        self._running = True
        self.mqtt.connect(MQTT_BROKER, MQTT_PORT, 60)
        self.mqtt.loop_start()
        self._recv_thread = threading.Thread(target=self._udp_recv_loop, daemon=True)
        self._recv_thread.start()
        self._keepalive_thread = threading.Thread(target=self._keep_alive_loop, daemon=True)
        self._keepalive_thread.start()
        self._ping_thread = threading.Thread(target=self._ping_loop, daemon=True)
        self._ping_thread.start()

    def handle_input(self):
        packet = self.get_packet(block=False)
        while packet:
            msg_type, payload, addr = packet
            if msg_type == "JOIN":
                client_id = len(self.clients) + 1
                self.clients[addr] = {"id": client_id, "last_seen": time.time()}
                self.send("JOIN_ACK", {"client_id": client_id, "seed": 12345}, addr)
            elif msg_type == "INPUT":
                if addr in self.clients:
                    self.clients[addr]["last_seen"] = time.time()
            packet = self.get_packet(block=False)


class NetClient(NetBase):
    def __init__(self, room_code: str):
        super().__init__(room_code)
        self.my_id = None
        self.joined = False

    def join(self):
        self._running = True
        self.mqtt.connect(MQTT_BROKER, MQTT_PORT, 60)
        self.mqtt.loop_start()
        self._recv_thread = threading.Thread(target=self._udp_recv_loop, daemon=True)
        self._recv_thread.start()
        self._keepalive_thread = threading.Thread(target=self._keep_alive_loop, daemon=True)
        self._keepalive_thread.start()
        self._ping_thread = threading.Thread(target=self._ping_loop, daemon=True)
        self._ping_thread.start()

    def handle_input(self):
        packet = self.get_packet(block=False)
        while packet:
            msg_type, payload, addr = packet
            if msg_type == "JOIN_ACK":
                self.my_id = payload["client_id"]
                self.joined = True
            packet = self.get_packet(block=False)

    def send_input(self, direction: list, actions: list):
        if self.joined and self.remote_addr:
            self.send("INPUT", {"dir": direction, "actions": actions})