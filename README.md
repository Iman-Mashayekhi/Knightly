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

All chess logic lives on the server. Clients manage lobby invitations and render the FEN they receive, so any technology that can speak WebSocket + JSON can be a client.

## Getting Started

### Server

```bash
cd server
pip install fastapi "uvicorn[standard]" python-chess coolname
uvicorn server:app --host 0.0.0.0 --port 8000
```

### Desktop client

```bash
cd clients/desktop
pip install PyQt6 python-chess
python client.py
```

Open two clients, invite an available player, and accept the invitation to start playing. The inviter plays White. Run the server with a single worker to share one in-memory lobby.

See [PROTOCOL.md](PROTOCOL.md) for the WebSocket protocol.

## Features

- [x] Online roster, editable names, and invitations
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
