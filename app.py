import os
import hashlib
import base64
import json
from flask import Flask, request, jsonify, send_from_directory
import requests
from requests_toolbelt.multipart.encoder import MultipartEncoder
import paho.mqtt.client as mqtt
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from cryptography.hazmat.primitives import padding

app = Flask(__name__, static_folder="static")

# === Signature ===
_SLOT5 = "HUNONICBIGBUG94d3c445e72ae7805fca3489edac9608c893e66b"
_SLOT6 = "accessKey98ccdcbbe7b5528bec0ca31bbe8d93b4e76590dd"
_ENV7 = 58

def _md5(text: str) -> str:
    return hashlib.md5(text.encode("utf-8")).hexdigest()

def _b64(text: str) -> str:
    return base64.b64encode(text.encode("utf-8")).decode("ascii")

def _is_zero(value: str) -> bool:
    if value == "":
        return True
    try:
        return float(value) == 0
    except ValueError:
        return False

def _accumulate(params: dict) -> int:
    acc = 0
    for key, raw in params.items():
        if key == "signature":
            continue
        value = "" if raw is None else str(raw)
        if _is_zero(value):
            k = str(key)
            acc += (ord(k[0]) if k else ord("a")) + _ENV7
        else:
            b = _b64(value)
            n = len(b)
            acc += ord(b[0]) + ord(b[n // 2]) + ord(b[n - 1])
    return acc

def hunonic_sign(params: dict) -> str:
    acc = _accumulate(params)
    return _md5("sha256fake" + "accessKey=" + _SLOT6 + _md5(str(acc)) + _SLOT5)

BASE_URL = "https://api.hunonicpro.com/v3/"
HEADERS = {"User-Agent": "okhttp/4.9.2"}

def encrypt_payload(key_b64: str, iv_b64: str, payload: dict) -> bytes:
    key = base64.b64decode(key_b64)
    iv = base64.b64decode(iv_b64)
    data = json.dumps(payload, separators=(",", ":")).encode()
    padder = padding.PKCS7(128).padder()
    padded = padder.update(data) + padder.finalize()
    cipher = Cipher(algorithms.AES(key), modes.CBC(iv))
    encryptor = cipher.encryptor()
    return encryptor.update(padded) + encryptor.finalize()

@app.route("/")
def index():
    return send_from_directory("static", "index.html")

@app.route("/api/login", methods=["POST"])
def login():
    data = request.json
    phone = data.get("phone", "").strip()
    password = data.get("password", "")
    if not phone or not password:
        return jsonify({"status": False, "message": "Thiếu số điện thoại hoặc mật khẩu"}), 400
    password_md5 = _md5(password)
    fields = {
        "password": password_md5,
        "app_name": "hunonic",
        "lang": "vi",
        "is_pro_app": "0",
        "phone": phone,
        "app_role": "1",
    }
    body = dict(fields)
    body["signature"] = hunonic_sign(fields)
    m = MultipartEncoder(fields=body)
    try:
        resp = requests.post(
            BASE_URL + "user/login",
            data=m,
            headers={**HEADERS, "Content-Type": m.content_type},
            timeout=30,
        )
        return jsonify(resp.json())
    except Exception as e:
        return jsonify({"status": False, "message": str(e)}), 500

@app.route("/api/devices", methods=["POST"])
def get_devices():
    data = request.json
    token_id = data.get("token_id")
    home_id = data.get("home_id", "")
    if not token_id:
        return jsonify({"status": False, "message": "Thiếu token"}), 400
    params = {
        "token_id": token_id,
        "home_id": str(home_id),
        "app_role": "1",
    }
    params["signature"] = hunonic_sign(params)
    qs = "&".join(f"{k}={v}" for k, v in params.items())
    try:
        resp = requests.post(
            f"{BASE_URL}device/listDeviceByHome?{qs}",
            data=b"",
            headers=HEADERS,
            timeout=30,
        )
        return jsonify(resp.json())
    except Exception as e:
        return jsonify({"status": False, "message": str(e)}), 500

@app.route("/api/control", methods=["POST"])
def control_device():
    data = request.json
    topicsub = data.get("topicsub")
    key = data.get("key")
    iv = data.get("iv")
    user_id = data.get("user_id")
    root_type = data.get("root_type", "wsdatic3v")
    action = data.get("action")  # 1 = on, 2 = off (hoặc theo kênh)
    if not all([topicsub, key, iv, user_id, action is not None]):
        return jsonify({"status": False, "message": "Thiếu thông tin điều khiển"}), 400

    payload = {
        "u": int(user_id),
        root_type: 0,
        "act_id": 0,
        "action": int(action)
    }
    try:
        encrypted = encrypt_payload(key, iv, payload)
        client = mqtt.Client(transport="websockets")
        client.username_pw_set("bestbug", "bigbugdmm")
        client.connect("103.109.43.24", 8080, 60)
        client.loop_start()
        client.publish(topicsub, encrypted, qos=1)
        client.loop_stop()
        client.disconnect()
        return jsonify({"status": True, "message": "Đã gửi lệnh"})
    except Exception as e:
        return jsonify({"status": False, "message": str(e)}), 500

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=False)
