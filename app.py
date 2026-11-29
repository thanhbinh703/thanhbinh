import os
import hashlib
import base64
from flask import Flask, request, jsonify, send_from_directory
import requests
from requests_toolbelt.multipart.encoder import MultipartEncoder

app = Flask(__name__, static_folder="static")

# === Signature logic ===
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
        result = resp.json()
        return jsonify(result)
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
        result = resp.json()
        return jsonify(result)
    except Exception as e:
        return jsonify({"status": False, "message": str(e)}), 500

@app.route("/api/homes", methods=["POST"])
def get_homes():
    data = request.json
    token_id = data.get("token_id")
    if not token_id:
        return jsonify({"status": False, "message": "Thiếu token"}), 400

    params = {"token_id": token_id, "app_role": "1"}
    params["signature"] = hunonic_sign(params)
    qs = "&".join(f"{k}={v}" for k, v in params.items())

    try:
        resp = requests.post(
            f"{BASE_URL}home/list?{qs}",
            data=b"",
            headers=HEADERS,
            timeout=30,
        )
        return jsonify(resp.json())
    except Exception as e:
        return jsonify({"status": False, "message": str(e)}), 500

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=False)