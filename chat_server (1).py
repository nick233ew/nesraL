#!/usr/bin/env python3
"""
Chat Server - Flask + WebSocket backend
Users: H (passcode: 123456) and A (passcode: 123456)
Run: pip install flask flask-socketio eventlet
     python chat_server.py
"""

from flask import Flask, request, jsonify, send_from_directory
from flask_socketio import SocketIO, emit, join_room, leave_room
import os
import json
from datetime import datetime

app = Flask(__name__, static_folder=".")
app.config["SECRET_KEY"] = "chat_secret_key_2024"

socketio = SocketIO(app, cors_allowed_origins="*", async_mode="threading")

# ── User credentials ──────────────────────────────────────────────────────────
USERS = {
    "H": {"passcode": "123456", "display": "H", "color": "#ff6b6b"},
    "A": {"passcode": "123456", "display": "A", "color": "#4ecdc4"},
}

# ── In-memory message history (resets on server restart) ─────────────────────
message_history = []

# ── Track online users ────────────────────────────────────────────────────────
online_users = {}   # sid -> username


# ── REST: Login ───────────────────────────────────────────────────────────────
@app.route("/login", methods=["POST"])
def login():
    data = request.get_json()
    username = data.get("username", "").strip().upper()
    passcode = data.get("passcode", "").strip()

    if username in USERS and USERS[username]["passcode"] == passcode:
        return jsonify({
            "success": True,
            "username": username,
            "color": USERS[username]["color"],
        })
    return jsonify({"success": False, "error": "Invalid username or passcode"}), 401


# ── REST: Message history ─────────────────────────────────────────────────────
@app.route("/history", methods=["GET"])
def history():
    return jsonify(message_history[-100:])   # last 100 messages


# ── Serve the frontend ────────────────────────────────────────────────────────
@app.route("/")
def index():
    return send_from_directory(".", "chat_client.html")


# ── WebSocket: Connect ────────────────────────────────────────────────────────
@socketio.on("connect")
def handle_connect():
    print(f"Client connected: {request.sid}")


# ── WebSocket: Join room ──────────────────────────────────────────────────────
@socketio.on("join")
def handle_join(data):
    username = data.get("username", "").upper()
    if username not in USERS:
        return

    join_room("main")
    online_users[request.sid] = username

    # Announce join
    system_msg = {
        "type": "system",
        "text": f"{username} joined the chat",
        "timestamp": datetime.now().strftime("%H:%M"),
    }
    emit("system", system_msg, to="main")

    # Send current online list to everyone
    emit("online_users", list(set(online_users.values())), to="main")
    print(f"{username} joined the main room")


# ── WebSocket: Chat message ───────────────────────────────────────────────────
@socketio.on("message")
def handle_message(data):
    sid = request.sid
    username = online_users.get(sid)
    if not username:
        return

    msg = {
        "type": "chat",
        "username": username,
        "color": USERS[username]["color"],
        "text": data.get("text", "").strip(),
        "timestamp": datetime.now().strftime("%H:%M"),
    }

    if not msg["text"]:
        return

    message_history.append(msg)

    # Broadcast to all in room
    emit("message", msg, to="main")
    print(f"[{msg['timestamp']}] {username}: {msg['text']}")


# ── WebSocket: Typing indicator ───────────────────────────────────────────────
@socketio.on("typing")
def handle_typing(data):
    username = online_users.get(request.sid)
    if username:
        emit("typing", {"username": username, "typing": data.get("typing", False)},
             to="main", include_self=False)


# ── WebSocket: Disconnect ─────────────────────────────────────────────────────
@socketio.on("disconnect")
def handle_disconnect():
    username = online_users.pop(request.sid, None)
    if username:
        leave_room("main")
        system_msg = {
            "type": "system",
            "text": f"{username} left the chat",
            "timestamp": datetime.now().strftime("%H:%M"),
        }
        emit("system", system_msg, to="main")
        emit("online_users", list(set(online_users.values())), to="main")
        print(f"{username} disconnected")


# ── Run ───────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    print("=" * 50)
    print("  Chat Server Starting")
    print("  Users: H (123456)  |  A (123456)")
    print("  Open http://localhost:5000 in your browser")
    print("=" * 50)
    socketio.run(app, host="0.0.0.0", port=5000, debug=True)
