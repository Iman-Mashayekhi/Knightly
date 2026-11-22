# Knightly (Online Chess)

Real-time multiplayer chess with a single Python server and multiple clients over WebSocket.

- **Server:** FastAPI + WebSocket, move validation with `python-chess`
- **Clients:** PyQt6 desktop (done), Android/Kotlin (planned), React web (planned)

## Architecture

```
Knightly/
  server/               FastAPI WebSocket server
  clients/
    desktop/            PyQt6 client
    android/            (planned)
    web-react/          (planned)
  PROTOCOL.md           Message protocol (JSON)
```

All chess logic lives on the server. Clients only send moves and render the FEN they receive, so any technology that can speak WebSocket + JSON can be a client.

## Getting Started

### Server

```bash
cd server
pip install fastapi "uvicorn[standard]" python-chess
uvicorn server:app --host 0.0.0.0 --port 8000
```

### Desktop client

```bash
cd clients/desktop-pyqt
pip install PyQt6 python-chess
python client.py
```

Run two instances of the client: the first joins as White, the second as Black.

## Protocol (v1)

All messages are JSON with a `type` field. Server messages also include `"v": 1`.

| Direction | Message |
|---|---|
| client → server | `{"type":"move","uci":"e2e4"}` |
| server → client | `{"type":"waiting"}` |
| server → client | `{"type":"start","color":"white","fen":"..."}` |
| server → client | `{"type":"move","uci":"e2e4","fen":"...","over":false,"result":null}` |
| server → client | `{"type":"error","message":"illegal move"}` |
| server → client | `{"type":"opponent_left"}` |

See [PROTOCOL.md](PROTOCOL.md) for details.

## Features

- [x] Matchmaking (first two connections are paired)
- [x] Server-side move validation
- [x] PyQt6 client with click-to-move and legal-move highlights
- [ ] Promotion picker
- [ ] Resign / draw offer
- [ ] Game clock
- [ ] Authentication (JWT)
- [ ] Android client
- [ ] React client

## License

MIT