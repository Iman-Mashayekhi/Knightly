import chess.svg
from PyQt6.QtCore import QRectF, Qt, pyqtSignal
from PyQt6.QtGui import QPainter
from PyQt6.QtSvg import QSvgRenderer
from PyQt6.QtWidgets import QSizePolicy, QWidget

BOARD_SIZE = 480


class BoardWidget(QWidget):
    square_clicked = pyqtSignal(int)

    def __init__(self):
        super().__init__()
        self.setMinimumSize(120, 120)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.orientation = chess.WHITE
        self.renderer = QSvgRenderer(self)

    def board_rect(self):
        """Largest centered square that fits the available widget area."""
        area = self.contentsRect()
        side = min(area.width(), area.height())
        return QRectF(area.x() + (area.width() - side) / 2,
                      area.y() + (area.height() - side) / 2,
                      side, side)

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
        self.renderer.load(svg.encode('utf-8'))
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        self.renderer.render(painter, self.board_rect())
        painter.end()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.update()

    def mousePressEvent(self, event):
        if event.button() != Qt.MouseButton.LeftButton:
            return
        rect = self.board_rect()
        x = event.position().x() - rect.x()
        y = event.position().y() - rect.y()
        side = rect.width()
        if side <= 0 or not (0 <= x < side and 0 <= y < side):
            return
        col, row = int(x * 8 / side), int(y * 8 / side)
        if self.orientation == chess.WHITE:
            sq = chess.square(col, 7 - row)
        else:
            sq = chess.square(7 - col, row)
        self.square_clicked.emit(sq)
