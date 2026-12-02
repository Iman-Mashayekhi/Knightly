import chess


class Game:
    def __init__(self, white, black):
        self.board = chess.Board()
        self.players = {chess.WHITE: white, chess.BLACK: black}
