import json
from pathlib import Path
from uuid import uuid4

import chess
from PyQt6.QtCore import QLockFile, QSettings, QStandardPaths, Qt, QUrl
from PyQt6.QtWebSockets import QWebSocket
from PyQt6.QtWidgets import (
    QHBoxLayout, QLabel, QLineEdit, QMainWindow, QPushButton, QTableWidget,
    QTableWidgetItem, QVBoxLayout, QWidget, QHeaderView, QAbstractItemView,
    QFrame, QInputDialog, QSizePolicy,
)

if __package__:
    from .BoardWidget import BoardWidget
else:
    from BoardWidget import BoardWidget

SERVER_URL = "ws://127.0.0.1:8000/ws"


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Online Chess")

        self.board = chess.Board()
        self.color = None          # chess.WHITE / chess.BLACK
        self.active = False
        self.selected = None
        self.lastmove = None
        self.opponent_id = None

        self.status = QLabel("Connecting...")
        self.status.setTextFormat(Qt.TextFormat.PlainText)
        self.status.setWordWrap(True)
        self.view = BoardWidget()
        self.view.square_clicked.connect(self.on_square)

        box = QVBoxLayout()
        box.addWidget(self.status)
        self.open_profile()
        self.player_id = None
        self.lobby = QWidget()
        lobby_box = QVBoxLayout(self.lobby)
        self.identity = QLabel()
        self.identity.setWordWrap(True)
        self.identity.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        lobby_box.addWidget(self.identity)
        editor = QHBoxLayout()
        self.name = QLineEdit()
        self.name.setMaxLength(64)
        save = QPushButton("Save name")
        save.clicked.connect(self.rename)
        self.name.returnPressed.connect(self.rename)
        editor.addWidget(self.name)
        editor.addWidget(save)
        lobby_box.addLayout(editor)
        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["Player", "ID", "Status", "Invitation"])
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        self.table.verticalHeader().setDefaultSectionSize(54)
        lobby_box.addWidget(self.table)
        self.lobby.setEnabled(False)
        box.addWidget(self.lobby, 1)

        self.game_page = QWidget()
        game_layout = QVBoxLayout(self.game_page)
        game_layout.setContentsMargins(0, 0, 0, 0)
        game_layout.setSpacing(8)

        opponent_bar = QFrame()
        opponent_bar.setObjectName("opponentBar")
        opponent_bar.setStyleSheet("""
            QFrame#opponentBar { background-color: #263445; border-radius: 6px; }
            QLabel { color: #ffffff; font-weight: bold; }
        """)
        bar_layout = QHBoxLayout(opponent_bar)
        bar_layout.setContentsMargins(12, 8, 12, 8)
        self.opponent_label = QLabel()
        self.opponent_label.setTextFormat(Qt.TextFormat.PlainText)
        self.opponent_label.setWordWrap(True)
        self.opponent_label.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        bar_layout.addWidget(self.opponent_label, 1)
        self.opponent_color = QLabel()
        bar_layout.addWidget(self.opponent_color)
        game_layout.addWidget(opponent_bar)
        game_layout.addWidget(self.view, 1)
        box.addWidget(self.game_page, 1)
        self.game_page.hide()

        root = QWidget()
        root.setLayout(box)
        self.setCentralWidget(root)
        self.resize(820, 550)

        self.ws = QWebSocket()
        self.ws.connected.connect(lambda: self.send("hello", token=self.token))
        self.ws.disconnected.connect(self.on_disconnected)
        self.ws.textMessageReceived.connect(self.on_message)
        self.ws.open(QUrl(SERVER_URL))

        self.redraw()

    def open_profile(self):
        directory = Path(QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppLocalDataLocation))
        directory.mkdir(parents=True, exist_ok=True)
        slot = 1
        while True:
            lock = QLockFile(str(directory / f"profile-{slot}.lock"))
            if lock.tryLock(0):
                break
            if lock.error() != QLockFile.LockError.LockFailedError:
                raise OSError("Unable to lock the local player profile")
            slot += 1
        self.profile_lock = lock
        self.profile = QSettings(str(directory / f"profile-{slot}.ini"), QSettings.Format.IniFormat)
        self.token = self.profile.value("token") or str(uuid4())
        self.profile.setValue("token", self.token)
        self.profile.sync()

    def send(self, kind, **data):
        self.ws.sendTextMessage(json.dumps({"type": kind, **data}))

    def rename(self):
        self.send("rename", name=self.name.text())

    def invite(self, player, name):
        color, accepted = QInputDialog.getItem(
            self, "Choose your color", f"Your color against {name}:",
            ["White", "Black"], 0, False,
        )
        if accepted and not self.active:
            self.send("invite", player=player, color=color.lower())

    def show_lobby(self):
        self.game_page.hide()
        self.opponent_id = None
        self.opponent_label.clear()
        self.opponent_color.clear()
        self.lobby.show()

    def render_lobby(self, msg):
        self.table.setRowCount(0)
        for row, player in enumerate(msg["players"]):
            key = player["id"]
            if self.active and key == self.opponent_id:
                self.opponent_label.setText(f"Opponent: {player['name']}")
            self.table.insertRow(row)
            values = [player["name"], key, "Playing" if player["playing"] else "Available"]
            for column, value in enumerate(values):
                self.table.setItem(row, column, QTableWidgetItem(value))
            if key == self.player_id:
                self.profile.setValue("name", player["name"])
                self.table.setItem(row, 3, QTableWidgetItem("You"))
                continue
            if player["playing"] or self.active:
                continue
            actions = [("Invite", "invite")]
            detail = None
            if key in msg["incoming"]:
                inviter_color = msg.get("incoming_colors", {}).get(key, "white")
                my_color = "Black" if inviter_color == "white" else "White"
                detail = f"Your color: {my_color}"
                actions = [("Accept", "accept"), ("Decline", "decline")]
            elif key in msg["outgoing"]:
                my_color = msg.get("outgoing_colors", {}).get(key, "white").capitalize()
                detail = f"Your color: {my_color}"
                actions = [("Cancel", "cancel")]
            cell = QWidget()
            layout = QVBoxLayout(cell)
            layout.setContentsMargins(3, 2, 3, 2)
            layout.setSpacing(2)
            if detail:
                layout.addWidget(QLabel(detail))
            buttons = QHBoxLayout()
            buttons.setContentsMargins(0, 0, 0, 0)
            for label, kind in actions:
                button = QPushButton(label)
                if kind == "invite":
                    button.clicked.connect(
                        lambda _, p=key, n=player["name"]: self.invite(p, n))
                else:
                    button.clicked.connect(lambda _, k=kind, p=key: self.send(k, player=p))
                buttons.addWidget(button)
            layout.addLayout(buttons)
            self.table.setCellWidget(row, 3, cell)

    def on_disconnected(self):
        self.active = False
        self.lobby.setEnabled(False)
        self.table.setRowCount(0)
        self.status.setText("Disconnected from server")
        self.show_lobby()

    def on_message(self, text):
        msg = json.loads(text)
        t = msg.get("type")

        if t == "welcome":
            self.player_id = msg["id"]
            self.identity.setText(f"Your ID: {self.player_id}")
            saved = self.profile.value("name") or msg["name"]
            self.name.setText(saved)
            if saved != msg["name"]:
                self.send("rename", name=saved)
            self.lobby.setEnabled(True)
            self.status.setText("Online players")

        elif t == "lobby":
            self.render_lobby(msg)
            return

        elif t == "start":
            self.color = chess.WHITE if msg["color"] == "white" else chess.BLACK
            self.view.orientation = self.color
            self.board = chess.Board(msg["fen"])
            self.lastmove = None
            self.selected = None
            self.opponent_id = msg.get("opponent_id")
            self.opponent_label.setText(f"Opponent: {msg.get('opponent_name', 'Unknown')}")
            self.opponent_color.setText("Black" if self.color == chess.WHITE else "White")
            self.lobby.hide()
            self.game_page.show()
            self.active = True
            self.update_status()

        elif t == "move":
            self.board = chess.Board(msg["fen"])
            self.lastmove = chess.Move.from_uci(msg["uci"])
            self.selected = None
            if msg["over"]:
                self.active = False
                self.status.setText(f"Game over: {msg['result']}")
            else:
                self.update_status()

        elif t == "error":
            self.status.setText(f"Error: {msg['message']}")

        elif t == "opponent_left":
            self.active = False
            self.status.setText("Opponent left the game")

        if not self.active:
            self.show_lobby()
        self.redraw()

    def send_move(self, uci):
        self.ws.sendTextMessage(json.dumps({"type": "move", "uci": uci}))

    # ---------- UI ----------
    def update_status(self):
        mine = self.board.turn == self.color
        name = "White" if self.color == chess.WHITE else "Black"
        self.status.setText(f"You are {name} - " + ("your turn" if mine else "opponent's turn"))

    def targets(self):
        if self.selected is None:
            return []
        return [m.to_square for m in self.board.legal_moves if m.from_square == self.selected]

    def redraw(self):
        self.view.draw(self.board, self.selected, self.targets(), self.lastmove)

    def on_square(self, sq):
        if not self.active or self.board.turn != self.color:
            return

        piece = self.board.piece_at(sq)

        if self.selected is None:
            if piece and piece.color == self.color:
                self.selected = sq
        else:
            move = chess.Move(self.selected, sq)
            p = self.board.piece_at(self.selected)
            if p and p.piece_type == chess.PAWN and chess.square_rank(sq) in (0, 7):
                move.promotion = chess.QUEEN  # promotion خودکار به وزیر

            if move in self.board.legal_moves:
                self.send_move(move.uci())  # صفحه با پاسخ سرور آپدیت میشه
                self.selected = None
            elif piece and piece.color == self.color:
                self.selected = sq
            else:
                self.selected = None

        self.redraw()
