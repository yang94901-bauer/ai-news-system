"""飞书开放平台客户端：tenant_access_token、发消息、事件解密。"""
import base64
import hashlib
import json
import threading
import time

import requests

from config import FEISHU_APP_ID, FEISHU_APP_SECRET, FEISHU_ENCRYPT_KEY

API = "https://open.feishu.cn/open-apis"

_token_cache = {"token": "", "expires_at": 0.0}
_token_lock = threading.Lock()


def tenant_access_token() -> str:
    with _token_lock:
        if _token_cache["token"] and time.time() < _token_cache["expires_at"]:
            return _token_cache["token"]
        r = requests.post(
            f"{API}/auth/v3/tenant_access_token/internal",
            json={"app_id": FEISHU_APP_ID, "app_secret": FEISHU_APP_SECRET},
            timeout=15,
        )
        data = r.json()
        if data.get("code") != 0:
            raise RuntimeError(f"飞书获取 token 失败: {data}")
        _token_cache["token"] = data["tenant_access_token"]
        _token_cache["expires_at"] = time.time() + data.get("expire", 7200) - 300
        return _token_cache["token"]


def send_text(receive_id: str, text: str, receive_id_type: str = "open_id") -> None:
    """给用户/群发一条文本消息。长消息自动分段（飞书单条上限约 150KB，这里保守分段）。"""
    for chunk in _split(text, 3500):
        r = requests.post(
            f"{API}/im/v1/messages",
            params={"receive_id_type": receive_id_type},
            headers={"Authorization": f"Bearer {tenant_access_token()}"},
            json={"receive_id": receive_id, "msg_type": "text", "content": json.dumps({"text": chunk}, ensure_ascii=False)},
            timeout=15,
        )
        data = r.json()
        if data.get("code") != 0:
            print(f"[feishu] 发消息失败: {data}")


def reply_message(message_id: str, text: str) -> None:
    """在原会话里回复某条消息。"""
    for chunk in _split(text, 3500):
        r = requests.post(
            f"{API}/im/v1/messages/{message_id}/reply",
            headers={"Authorization": f"Bearer {tenant_access_token()}"},
            json={"msg_type": "text", "content": json.dumps({"text": chunk}, ensure_ascii=False)},
            timeout=15,
        )
        data = r.json()
        if data.get("code") != 0:
            print(f"[feishu] 回复消息失败: {data}")


def _split(text: str, size: int):
    text = text or "（空）"
    return [text[i : i + size] for i in range(0, len(text), size)] or ["（空）"]


def decrypt_event(encrypt_str: str) -> dict:
    """解密事件（开启了 Encrypt Key 时）。AES-256-CBC，key=sha256(encrypt_key)，iv=密文前16字节。"""
    from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

    key = hashlib.sha256(FEISHU_ENCRYPT_KEY.encode()).digest()
    raw = base64.b64decode(encrypt_str)
    iv, cipher_text = raw[:16], raw[16:]
    decryptor = Cipher(algorithms.AES(key), modes.CBC(iv)).decryptor()
    padded = decryptor.update(cipher_text) + decryptor.finalize()
    plain = padded[: -padded[-1]]
    return json.loads(plain.decode("utf-8"))
