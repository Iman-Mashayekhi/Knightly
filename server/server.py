import asyncio
from hashlib import sha256
from uuid import UUID, uuid4

import chess
from coolname import generate_slug
from fastapi import FastAPI, WebSocket, WebSocketDisconnect

if __package__:
    from .Game import Game
else:
    from Game import Game

app = FastAPI()
players = {}
outboxes = {}
games = {}
invitations = {}  # (inviter, invitee) -> inviter color


def send(player, **message):
    outboxes[player].put_nowait({"v": 2, **message})


def publish():
    roster = [{"id": key, "name": name, "playing": key in games}
              for key, name in players.items()]
    for key in players:
        send(key, type="lobby", players=roster,
             incoming=[a for a, b in invitations if b == key],
             outgoing=[b for a, b in invitations if a == key],
             incoming_colors={a: color for (a, b), color in invitations.items() if b == key},
             outgoing_colors={b: color for (a, b), color in invitations.items() if a == key})


def clear_invites(*ids):
    for pair in list(invitations):
        if any(i in pair for i in ids):
            del invitations[pair]


def handle(player, msg):
    kind = msg.get("type")
    if kind == "rename":
        name = msg.get("name")
        if not isinstance(name, str) or not 1 <= len(name.strip()) <= 64 or not name.strip().isprintable():
            raise ValueError("Use a name of 1 to 64 printable characters")
        players[player] = name.strip()
    elif kind in ("invite", "accept", "decline", "cancel"):
        peer = msg.get("player")
        if not isinstance(peer, str) or peer not in players or peer == player or peer in games or player in games:
            raise ValueError("Player unavailable")
        if kind == "invite":
            if (peer, player) in invitations:
                raise ValueError("This player already invited you")
            color = msg.get("color", "white")
            if color not in ("white", "black"):
                raise ValueError("Invalid color: choose white or black")
            pair = (player, peer)
            if pair in invitations:
                raise ValueError("Invitation already sent")
            invitations[pair] = color
        else:
            pair = (player, peer) if kind == "cancel" else (peer, player)
            if pair not in invitations:
                raise ValueError("Invitation has expired")
            inviter_color = invitations.pop(pair)
            if kind == "accept":
                clear_invites(peer, player)
                # The inviter chooses their own color; the invitee gets the other.
                white, black = (peer, player) if inviter_color == "white" else (player, peer)
                game = Game(white, black)
                for color, key in game.players.items():
                    games[key] = (game, color)
                    opponent = game.players[not color]
                    send(key, type="start", color="white" if color else "black",
                         fen=game.board.fen(), opponent_id=opponent,
                         opponent_name=players[opponent])
    elif kind == "move":
        if player not in games:
            raise ValueError("no active game")
        game, color = games[player]
        if game.board.turn != color:
            raise ValueError("not your turn")
        uci = msg.get("uci")
        if not isinstance(uci, str):
            raise ValueError("bad message")
        try:
            move = chess.Move.from_uci(uci)
        except ValueError:
            raise ValueError("illegal move") from None
        if move not in game.board.legal_moves:
            raise ValueError("illegal move")
        game.board.push(move)
        over = game.board.is_game_over()
        for key in game.players.values():
            send(key, type="move", uci=uci, fen=game.board.fen(), over=over,
                 result=game.board.result() if over else None)
            if over:
                del games[key]
        if not over:
            return
    else:
        raise ValueError("unknown type")
    publish()


async def write_messages(ws, queue):
    while True:
        await ws.send_json(await queue.get())


async def read_messages(ws, player):
    while True:
        try:
            msg = await ws.receive_json()
            if not isinstance(msg, dict):
                raise ValueError("bad message")
            handle(player, msg)
        except ValueError as exc:
            send(player, type="error", message=str(exc))


@app.get("/")
def health():
    return "server is running."


@app.websocket("/ws")
async def ws_endpoint(ws: WebSocket):
    await ws.accept()
    try:
        hello = await ws.receive_json()
        if not isinstance(hello, dict) or hello.get("type") != "hello":
            raise ValueError()
        token = UUID(str(hello.get("token", uuid4())))
    except WebSocketDisconnect:
        return
    except (ValueError, TypeError):
        await ws.close(code=1008)
        return
    player = sha256(token.bytes).hexdigest()[:32]
    if player in players:
        await ws.close(code=1008, reason="Profile already connected")
        return
    players[player] = generate_slug(2)
    outboxes[player] = asyncio.Queue()
    send(player, type="welcome", id=player, name=players[player])
    publish()
    tasks = [asyncio.create_task(read_messages(ws, player)),
             asyncio.create_task(write_messages(ws, outboxes[player]))]
    try:
        done, _ = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
        for task in done:
            task.result()
    except (WebSocketDisconnect, OSError):
        pass
    finally:
        del players[player], outboxes[player]
        clear_invites(player)
        if player in games:
            game, color = games.pop(player)
            peer = game.players[not color]
            del games[peer]
            send(peer, type="opponent_left")
        publish()
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
