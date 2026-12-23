"""crypto.py — Шифрование пакетов и защита аккаунта."""
import json
import hmac
import hashlib
from nacl.secret import SecretBox

def derive_room_key(room_code: str) -> bytes:
    """Превращает код комнаты (например, FAFS34) в 32-байтный ключ."""
    return hashlib.sha256(room_code.upper().encode('utf-8')).digest()

def make_box(key: bytes) -> SecretBox:
    """Создает экземпляр бокса для шифрования. Делать один раз на сессию."""
    return SecretBox(key)

def pack(msg_type: str, payload: dict, box: SecretBox) -> bytes:
    """
    Упаковывает и шифрует сообщение. 
    PyNaCl автоматически генерирует nonce, шифрует данные и добавляет MAC (подпись).
    """
    data = json.dumps({"t": msg_type, "p": payload}).encode('utf-8')
    return box.encrypt(data)

def unpack(raw_bytes: bytes, box: SecretBox) -> tuple[str, dict] | None:
    """
    Расшифровывает сообщение. Возвращает (тип, данные) или None при ошибке.
    PyNaCl автоматически извлекает nonce, проверяет MAC и расшифровывает.
    """
    try:
        decrypted = box.decrypt(raw_bytes)
        msg = json.loads(decrypted.decode('utf-8'))
        return msg["t"], msg["p"]
    except Exception:
        # Любая ошибка (битый пакет, неверный ключ, подделка) вернет None
        return None

def sign_account_data(data: dict, app_secret: str) -> str:
    """Создает HMAC-SHA256 подпись для account.json."""
    msg = json.dumps(data, sort_keys=True).encode('utf-8')
    key = app_secret.encode('utf-8')
    return hmac.new(key, msg, hashlib.sha256).hexdigest()

def verify_account_data(data: dict, signature: str, app_secret: str) -> bool:
    """Проверяет подпись account.json."""
    expected_sig = sign_account_data(data, app_secret)
    return hmac.compare_digest(expected_sig, signature)