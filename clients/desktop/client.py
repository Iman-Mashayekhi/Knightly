import json
import sys

import chess
import chess.svg
from PyQt6.QtCore import QUrl, pyqtSignal
from PyQt6.QtSvgWidgets import QSvgWidget
from PyQt6.QtWebSockets import QWebSocket
from PyQt6.QtWidgets import QApplication, QLabel, QMainWindow, QVBoxLayout, QWidget

SERVER_URL = "ws://127.0.0.1:8000/ws"
BOARD_SIZE = 480


class BoardWidget(QSvgWidget):
    square_clicked = pyqtSignal(int)

    def __init__(self):
        super().__init__()
        self.setFixedSize(BOARD_SIZE, BOARD_SIZE)
        self.orientation = chess.WHITE

    def draw(self, board, selected=None, targets=(), lastmove=None):
        squares = chess.SquareSet(targets)
        if selected is not None:
            squares.add(selected)
        svg = chess.svg.board(
            board,
            orientation=self.orientation,
            size=BOARD_SIZE,
            coordinates=False,
            lastmove=lastmove,
            squares=squares,
            check=board.king(board.turn) if board.is_check() else None,
        )
        self.load(svg.encode())

    def mousePressEvent(self, e):
        cell = BOARD_SIZE / 8
        col = int(e.position().x() // cell)
        row = int(e.position().y() // cell)
        if not (0 <= col < 8 and 0 <= row < 8):
            return
        if self.orientation == chess.WHITE:
            sq = chess.square(col, 7 - row)
        else:
            sq = chess.square(7 - col, row)
        self.square_clicked.emit(sq)


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Online Chess")

        self.board = chess.Board()
        self.color = None          # chess.WHITE / chess.BLACK
        self.active = False
        self.selected = None
        self.lastmove = None

        self.status = QLabel("Connecting...")
        self.view = BoardWidget()
        self.view.square_clicked.connect(self.on_square)

        box = QVBoxLayout()
        box.addWidget(self.status)
        box.addWidget(self.view)
        root = QWidget()
        root.setLayout(box)
        self.setCentralWidget(root)

        self.ws = QWebSocket()
        self.ws.connected.connect(lambda: self.status.setText("Connected, waiting..."))
        self.ws.disconnected.connect(self.on_disconnected)
        self.ws.textMessageReceived.connect(self.on_message)
        self.ws.open(QUrl(SERVER_URL))

        self.redraw()

    # ---------- network ----------
    def on_disconnected(self):
        self.active = False
        self.status.setText("Disconnected from server")

    def on_message(self, text):
        msg = json.loads(text)
        t = msg.get("type")

        if t == "waiting":
            self.status.setText("Waiting for an opponent...")

        elif t == "start":
            self.color = chess.WHITE if msg["color"] == "white" else chess.BLACK
            self.view.orientation = self.color
            self.board = chess.Board(msg["fen"])
            self.lastmove = None
            self.selected = None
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


if __name__ == "__main__":
    app = QApplication(sys.argv)
    w = MainWindow()
    w.show()
    sys.exit(app.exec())