# Chess WebSocket Protocol (v2)

## Connection

- Endpoint: `ws://<host>:8000/ws` (use `wss://` in production)
- Transport: WebSocket, text frames
- Encoding: JSON (UTF-8)

Clients send a hello frame after connecting. A game starts when its recipient accepts an invitation. The inviter plays White.

## Message format

Every message is a JSON object with a `type` field.

- **Server → client** messages also include `"v"`, the protocol version (currently `2`).
- Clients should ignore unknown `type` values and unknown fields, so new features can be added without breaking old clients.

## Client → Server

- Send `{"type":"hello","token":"<private profile UUID>"}` first. Reuse the token to keep the same public ID. A simultaneous connection using the same profile is rejected.
- Send `{"type":"rename","name":"..."}` to change your display name (1–64 printable characters after trimming).
- Send `{"type":"invite","player":"<peer ID>"}` to invite an available player. Use the same shape with `accept` or `decline` for incoming invitations, or `cancel` for outgoing ones.

### `move`

Play a move in the current game.

```json
{ "type": "move", "uci": "e2e4" }
```

| Field | Type | Description |
|---|---|---|
| `uci` | string | Move in UCI notation (`e2e4`, promotion: `e7e8q`) |

Errors returned if the message is rejected: `bad message`, `unknown type`, `no active game`, `not your turn`, `illegal move`.

## Server → Client

### Lobby messages

The server replies to hello with `{"v":2,"type":"welcome","id":"...","name":"..."}`. It broadcasts personalized `lobby` snapshots on membership, name, invitation and availability changes. Each snapshot contains a `players` array of objects with `id`, `name` and boolean `playing`, plus `incoming` and `outgoing` arrays of peer IDs.

### `start`

Opponent found, game begins.

```json
{ "v": 2, "type": "start", "color": "white", "fen": "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1" }
```

| Field | Type | Description |
|---|---|---|
| `color` | `"white"` \| `"black"` | Your color |
| `fen` | string | Initial position |

### `move`

Sent to **both** players after every accepted move.

```json
{ "v": 2, "type": "move", "uci": "e2e4", "fen": "...", "over": false, "result": null }
```

| Field | Type | Description |
|---|---|---|
| `uci` | string | The move that was played |
| `fen` | string | Position after the move |
| `over` | bool | `true` if the game has ended |
| `result` | string \| null | `"1-0"`, `"0-1"`, `"1/2-1/2"` when over, otherwise `null` |

### `error`

The last client message was rejected. The game state is unchanged.

```json
{ "v": 2, "type": "error", "message": "illegal move" }
```

### `opponent_left`

The opponent disconnected. The game is removed from the server.

```json
{ "v": 2, "type": "opponent_left" }
```

## Versioning rules

- Adding a new message `type` or a new optional field: **no version bump**.
- Renaming/removing a field or changing its meaning: bump `v`.

## Planned (not implemented yet)

`resign`, `draw_offer`, game clock, authentication token (`/ws?token=...`), spectating.
