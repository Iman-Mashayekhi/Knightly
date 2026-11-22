import chess
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from pydantic import BaseModel, ValidationError

PROTOCOL_VERSION = 1
app = FastAPI()


class MoveMsg(BaseModel):
    type: str
    uci: str


class Game:
    def __init__(self, white: WebSocket, black: WebSocket):
        self.board = chess.Board()
        self.players = {chess.WHITE: white, chess.BLACK: black}


waiting: WebSocket | None = None
games: dict[WebSocket, tuple[Game, bool]] = {}


async def send(ws: WebSocket, **data):
    await ws.send_json({"v": PROTOCOL_VERSION, **data})


@app.get("/")
def health():
    return 'server is running.';


@app.websocket("/ws")
async def ws_endpoint(ws: WebSocket):
    global waiting
    await ws.accept()

    if waiting is None:
        waiting = ws
        await send(ws, type="waiting")
    else:
        opp, waiting = waiting, None
        g = Game(opp, ws)
        games[opp] = (g, chess.WHITE)
        games[ws] = (g, chess.BLACK)
        await send(opp, type="start", color="white", fen=g.board.fen())
        await send(ws, type="start", color="black", fen=g.board.fen())

    try:
        while True:
            try:
                msg = MoveMsg(**await ws.receive_json())
            except (ValueError, TypeError, ValidationError):
                await send(ws, type="error", message="bad message")
                continue

            if msg.type != "move":
                await send(ws, type="error", message="unknown type")
                continue
            if ws not in games:
                await send(ws, type="error", message="no active game")
                continue

            g, color = games[ws]
            if g.board.turn != color:
                await send(ws, type="error", message="not your turn")
                continue

            try:
                move = g.board.parse_uci(msg.uci)  # illegal -> ValueError
            except ValueError:
                await send(ws, type="error", message="illegal move")
                continue

            g.board.push(move)
            over = g.board.is_game_over()
            payload = dict(type="move", uci=msg.uci, fen=g.board.fen(),
                           over=over, result=g.board.result() if over else None)
            for p in g.players.values():
                await send(p, **payload)

            if over:
                for p in g.players.values():
                    games.pop(p, None)

    except WebSocketDisconnect:
        if waiting is ws:
            waiting = None
        if ws in games:
            g, color = games.pop(ws)
            opp = g.players[not color]
            games.pop(opp, None)
            try:
                await send(opp, type="opponent_left")
            except Exception:
                pass