# -*- coding: utf-8 -*-
"""Локальный backend Device Panel. Не выполняет SSH и не обращается к удалённым хостам."""
from __future__ import print_function
import os
import re
import uuid
from functools import wraps

from flask import Flask, jsonify, request, session, send_from_directory, abort
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from dotenv import load_dotenv
import mysql.connector
from mysql.connector import Error

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), os.pardir))
load_dotenv(os.path.join(ROOT, ".env"))

app = Flask(__name__, static_folder=ROOT, static_url_path="")
app.config["SECRET_KEY"] = os.getenv("FLASK_SECRET_KEY", "")
app.config["MAX_CONTENT_LENGTH"] = int(os.getenv("MAX_UPLOAD_MB", "20")) * 1024 * 1024
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["SESSION_COOKIE_SECURE"] = os.getenv("COOKIE_SECURE", "false").lower() == "true"

STORAGE_ROOT = os.path.abspath(os.path.join(ROOT, os.getenv("FILE_STORAGE_DIR", "storage")))
os.makedirs(STORAGE_ROOT, exist_ok=True)

def db():
    return mysql.connector.connect(
        host=os.getenv("MYSQL_HOST", "127.0.0.1"),
        port=int(os.getenv("MYSQL_PORT", "3306")),
        user=os.getenv("MYSQL_USER", "device_panel"),
        password=os.getenv("MYSQL_PASSWORD", ""),
        database=os.getenv("MYSQL_DATABASE", "device_panel"),
        charset="utf8mb4",
        use_unicode=True
    )

def json_error(message, status=400):
    return jsonify({"ok": False, "error": message}), status

def audit(user_id, action, details=""):
    conn = db()
    cur = conn.cursor()
    try:
        cur.execute("INSERT INTO audit_log(user_id, action, details) VALUES(%s,%s,%s)",
                    (user_id, action, details[:500]))
        conn.commit()
    finally:
        cur.close()
        conn.close()

def current_user():
    uid = session.get("user_id")
    if not uid:
        return None
    conn = db()
    cur = conn.cursor(dictionary=True)
    try:
        cur.execute("SELECT id, public_id, username, first_name, last_name, external_url, role, is_active "
                    "FROM users WHERE id=%s", (uid,))
        user = cur.fetchone()
        if not user or not user["is_active"]:
            session.clear()
            return None
        return user
    finally:
        cur.close()
        conn.close()

def login_required(fn):
    @wraps(fn)
    def wrapped(*args, **kwargs):
        user = current_user()
        if not user:
            return json_error("Требуется вход в систему.", 401)
        return fn(*args, **kwargs)
    return wrapped

def admin_required(fn):
    @wraps(fn)
    def wrapped(*args, **kwargs):
        user = current_user()
        if not user:
            return json_error("Требуется вход в систему.", 401)
        if user["role"] != "admin":
            return json_error("Недостаточно прав: действие доступно администратору.", 403)
        return fn(*args, **kwargs)
    return wrapped

def csrf_required(fn):
    @wraps(fn)
    def wrapped(*args, **kwargs):
        expected = session.get("csrf_token")
        supplied = request.headers.get("X-CSRF-Token", "")
        if not expected or supplied != expected:
            return json_error("Проверка CSRF не пройдена. Обнови страницу и повтори.", 403)
        return fn(*args, **kwargs)
    return wrapped

def valid_device(data):
    name = str(data.get("name", "")).strip()
    ip = str(data.get("ip", "")).strip()
    try:
        port = int(data.get("port", 22))
    except (TypeError, ValueError):
        return None, "Порт должен быть числом."
    kind = data.get("type", "dynamic")
    if not name or len(name) > 160:
        return None, "Укажи название устройства (до 160 символов)."
    if not ip or len(ip) > 64:
        return None, "Укажи IP/подпись адреса (до 64 символов)."
    if port < 1 or port > 65535:
        return None, "Порт должен быть от 1 до 65535."
    if kind not in ("fixed", "dynamic"):
        return None, "Неизвестный тип списка."
    return {"name": name, "ip": ip, "port": port, "type": kind,
            "description": str(data.get("description", ""))[:255]}, None

def device_json(row, favorite=False):
    return {"id": row["id"], "name": row["name"], "ip": row["ip"],
            "port": row["port"], "type": row["device_type"],
            "description": row["description"], "favorite": bool(favorite),
            "connection_status": "disabled"}

def device_storage(device_id):
    # Только каталоги внутри локальной папки проекта.
    path = os.path.abspath(os.path.join(STORAGE_ROOT, "device_" + str(int(device_id))))
    if os.path.commonpath([STORAGE_ROOT, path]) != STORAGE_ROOT:
        raise ValueError("Invalid storage path")
    os.makedirs(path, exist_ok=True)
    return path

@app.route("/")
def index():
    return send_from_directory(ROOT, "index.html")

@app.route("/api/health")
def health():
    try:
        conn = db()
        conn.close()
        return jsonify({"ok": True, "database": "connected", "network_devices": "disabled"})
    except Error:
        return json_error("Не удалось подключиться к MySQL. Проверь .env и запущенную службу MySQL.", 503)

@app.route("/api/auth/me")
def auth_me():
    user = current_user()
    if not user:
        return jsonify({"ok": True, "authenticated": False})
    token = session.get("csrf_token")
    if not token:
        token = uuid.uuid4().hex
        session["csrf_token"] = token
    return jsonify({"ok": True, "authenticated": True, "user": user, "csrf_token": token})

@app.route("/api/auth/login", methods=["POST"])
def auth_login():
    data = request.get_json(silent=True) or {}
    username = str(data.get("username", "")).strip()
    password = str(data.get("password", ""))
    if not username or not password:
        return json_error("Введи логин и пароль.")
    conn = db()
    cur = conn.cursor(dictionary=True)
    try:
        cur.execute("SELECT * FROM users WHERE username=%s AND is_active=1", (username,))
        user = cur.fetchone()
        if not user or not check_password_hash(user["password_hash"], password):
            return json_error("Неверный логин или пароль.", 401)
        session.clear()
        session["user_id"] = user["id"]
        session["csrf_token"] = uuid.uuid4().hex
        audit(user["id"], "login", "Вход в панель")
        return jsonify({"ok": True, "user": {"id": user["id"], "public_id": user["public_id"],
            "username": user["username"], "first_name": user["first_name"],
            "last_name": user["last_name"], "external_url": user["external_url"],
            "role": user["role"]}, "csrf_token": session["csrf_token"]})
    finally:
        cur.close()
        conn.close()

@app.route("/api/auth/logout", methods=["POST"])
@login_required
@csrf_required
def auth_logout():
    user = current_user()
    audit(user["id"], "logout", "Выход из панели")
    session.clear()
    return jsonify({"ok": True})

@app.route("/api/users", methods=["GET"])
@admin_required
def users_list():
    conn = db()
    cur = conn.cursor(dictionary=True)
    try:
        cur.execute("SELECT id, public_id, username, first_name, last_name, external_url, role, is_active, created_at "
                    "FROM users ORDER BY id")
        return jsonify({"ok": True, "users": cur.fetchall()})
    finally:
        cur.close()
        conn.close()

@app.route("/api/users", methods=["POST"])
@admin_required
@csrf_required
def users_create():
    data = request.get_json(silent=True) or {}
    username = str(data.get("username", "")).strip()
    password = str(data.get("password", ""))
    role = data.get("role", "user")
    if not re.match(r"^[A-Za-z0-9_.-]{3,80}$", username):
        return json_error("Логин: 3–80 символов, латиница, цифры, точка, дефис или подчёркивание.")
    if len(password) < 10:
        return json_error("Пароль должен содержать не менее 10 символов.")
    if role not in ("admin", "user"):
        return json_error("Недопустимая роль.")
    first_name = str(data.get("first_name", ""))[:100]
    last_name = str(data.get("last_name", ""))[:100]
    external_url = str(data.get("external_url", ""))[:500]
    if external_url and not external_url.startswith(("https://", "http://")):
        return json_error("Ссылка должна начинаться с http:// или https://.")
    conn = db()
    cur = conn.cursor()
    try:
        cur.execute("INSERT INTO users(public_id,username,password_hash,first_name,last_name,external_url,role) "
                    "VALUES(%s,%s,%s,%s,%s,%s,%s)",
                    (str(uuid.uuid4()), username, generate_password_hash(password),
                     first_name, last_name, external_url, role))
        conn.commit()
        new_id = cur.lastrowid
        audit(session["user_id"], "user_created", "Создан пользователь " + username)
        return jsonify({"ok": True, "id": new_id}), 201
    except mysql.connector.IntegrityError:
        conn.rollback()
        return json_error("Такой логин уже существует.", 409)
    finally:
        cur.close()
        conn.close()

@app.route("/api/users/<int:user_id>/active", methods=["PATCH"])
@admin_required
@csrf_required
def user_active(user_id):
    data = request.get_json(silent=True) or {}
    active = 1 if data.get("active") else 0
    if user_id == session["user_id"] and not active:
        return json_error("Нельзя отключить собственную учётную запись.")
    conn = db()
    cur = conn.cursor()
    try:
        cur.execute("UPDATE users SET is_active=%s WHERE id=%s", (active, user_id))
        conn.commit()
        if cur.rowcount == 0:
            return json_error("Пользователь не найден.", 404)
        audit(session["user_id"], "user_status_changed", "Изменён статус пользователя " + str(user_id))
        return jsonify({"ok": True})
    finally:
        cur.close()
        conn.close()

@app.route("/api/devices", methods=["GET"])
@login_required
def devices_list():
    user = current_user()
    conn = db()
    cur = conn.cursor(dictionary=True)
    try:
        cur.execute("SELECT d.*, (f.user_id IS NOT NULL) AS favorite FROM devices d "
                    "LEFT JOIN favorites f ON f.device_id=d.id AND f.user_id=%s ORDER BY d.name", (user["id"],))
        rows = cur.fetchall()
        return jsonify({"ok": True, "devices": [device_json(r, r["favorite"]) for r in rows]})
    finally:
        cur.close()
        conn.close()

@app.route("/api/devices", methods=["POST"])
@admin_required
@csrf_required
def device_create():
    data, error = valid_device(request.get_json(silent=True) or {})
    if error:
        return json_error(error)
    conn = db()
    cur = conn.cursor()
    try:
        cur.execute("INSERT INTO devices(name,ip,port,device_type,description,created_by) VALUES(%s,%s,%s,%s,%s,%s)",
                    (data["name"], data["ip"], data["port"], data["type"], data["description"], session["user_id"]))
        conn.commit()
        audit(session["user_id"], "device_created", data["name"])
        return jsonify({"ok": True, "id": cur.lastrowid}), 201
    finally:
        cur.close()
        conn.close()

@app.route("/api/devices/<int:device_id>", methods=["PATCH"])
@admin_required
@csrf_required
def device_update(device_id):
    data, error = valid_device(request.get_json(silent=True) or {})
    if error:
        return json_error(error)
    conn = db()
    cur = conn.cursor()
    try:
        cur.execute("UPDATE devices SET name=%s,ip=%s,port=%s,device_type=%s,description=%s WHERE id=%s",
                    (data["name"], data["ip"], data["port"], data["type"], data["description"], device_id))
        conn.commit()
        if not cur.rowcount:
            return json_error("Устройство не найдено.", 404)
        audit(session["user_id"], "device_updated", data["name"])
        return jsonify({"ok": True})
    finally:
        cur.close()
        conn.close()

@app.route("/api/devices/<int:device_id>", methods=["DELETE"])
@admin_required
@csrf_required
def device_delete(device_id):
    conn = db()
    cur = conn.cursor()
    try:
        cur.execute("DELETE FROM devices WHERE id=%s", (device_id,))
        conn.commit()
        if not cur.rowcount:
            return json_error("Устройство не найдено.", 404)
        audit(session["user_id"], "device_deleted", "ID " + str(device_id))
        return jsonify({"ok": True})
    finally:
        cur.close()
        conn.close()

@app.route("/api/devices/<int:device_id>/favorite", methods=["PUT", "DELETE"])
@login_required
@csrf_required
def device_favorite(device_id):
    user = current_user()
    conn = db()
    cur = conn.cursor()
    try:
        if request.method == "PUT":
            cur.execute("INSERT IGNORE INTO favorites(user_id,device_id) VALUES(%s,%s)", (user["id"], device_id))
        else:
            cur.execute("DELETE FROM favorites WHERE user_id=%s AND device_id=%s", (user["id"], device_id))
        conn.commit()
        return jsonify({"ok": True})
    finally:
        cur.close()
        conn.close()

@app.route("/api/devices/<int:device_id>/files", methods=["GET"])
@login_required
def files_list(device_id):
    if not get_device_exists(device_id):
        return json_error("Устройство не найдено.", 404)
    folder = device_storage(device_id)
    files = []
    for name in sorted(os.listdir(folder)):
        path = os.path.join(folder, name)
        if os.path.isfile(path):
            files.append({"name": name, "size": os.path.getsize(path)})
    return jsonify({"ok": True, "files": files, "storage": "local-demo-only"})

def get_device_exists(device_id):
    conn = db()
    cur = conn.cursor()
    try:
        cur.execute("SELECT id FROM devices WHERE id=%s", (device_id,))
        return cur.fetchone() is not None
    finally:
        cur.close()
        conn.close()

@app.route("/api/devices/<int:device_id>/files", methods=["POST"])
@login_required
@csrf_required
def files_upload(device_id):
    if not get_device_exists(device_id):
        return json_error("Устройство не найдено.", 404)
    if "file" not in request.files:
        return json_error("Файл не выбран.")
    uploaded = request.files["file"]
    name = secure_filename(uploaded.filename or "")
    if not name:
        return json_error("Недопустимое имя файла.")
    folder = device_storage(device_id)
    target = os.path.abspath(os.path.join(folder, name))
    if os.path.commonpath([folder, target]) != folder:
        return json_error("Недопустимый путь.")
    if os.path.exists(target):
        return json_error("Файл с таким именем уже существует.", 409)
    uploaded.save(target)
    user = current_user()
    audit(user["id"], "file_uploaded", "device=%s file=%s" % (device_id, name))
    return jsonify({"ok": True, "name": name}), 201

@app.route("/api/devices/<int:device_id>/files/<path:filename>", methods=["GET"])
@login_required
def files_download(device_id, filename):
    if not get_device_exists(device_id):
        return json_error("Устройство не найдено.", 404)
    safe = secure_filename(filename)
    if not safe or safe != filename:
        return json_error("Недопустимое имя файла.")
    folder = device_storage(device_id)
    if not os.path.isfile(os.path.join(folder, safe)):
        return json_error("Файл не найден.", 404)
    return send_from_directory(folder, safe, as_attachment=True)

@app.errorhandler(413)
def too_large(_error):
    return json_error("Файл превышает установленный лимит загрузки.", 413)

@app.errorhandler(404)
def not_found(_error):
    if request.path.startswith("/api/"):
        return json_error("Маршрут не найден.", 404)
    return "Страница не найдена", 404

def bootstrap_admin():
    username = os.getenv("ADMIN_USERNAME", "admin")
    password = os.getenv("ADMIN_PASSWORD", "")
    if not password or len(password) < 10:
        raise RuntimeError("Задай ADMIN_PASSWORD длиной не менее 10 символов в .env")
    conn = db()
    cur = conn.cursor()
    try:
        cur.execute("SELECT COUNT(*) FROM users")
        count = cur.fetchone()[0]
        if count == 0:
            cur.execute("INSERT INTO users(public_id,username,password_hash,first_name,last_name,role) "
                        "VALUES(%s,%s,%s,%s,%s,'admin')",
                        (str(uuid.uuid4()), username, generate_password_hash(password),
                         os.getenv("ADMIN_FIRST_NAME", "System"), os.getenv("ADMIN_LAST_NAME", "Administrator")))
            conn.commit()
            print("Создана первая учётная запись администратора:", username)
    finally:
        cur.close()
        conn.close()

if __name__ == "__main__":
    if not app.config["SECRET_KEY"] or len(app.config["SECRET_KEY"]) < 32:
        raise RuntimeError("Задай FLASK_SECRET_KEY (не менее 32 символов) в .env")
    try:
        bootstrap_admin()
    except Error as exc:
        raise RuntimeError("Ошибка MySQL. Проверь создание базы и настройки .env: %s" % exc)
    host = os.getenv("APP_HOST", "127.0.0.1")
    port = int(os.getenv("APP_PORT", "5000"))
    debug = os.getenv("APP_DEBUG", "false").lower() == "true"
    app.run(host=host, port=port, debug=debug)
