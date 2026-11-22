# Chess WebSocket Protocol (v1)

## Connection

- Endpoint: `ws://<host>:8000/ws` (use `wss://` in production)
- Transport: WebSocket, text frames
- Encoding: JSON (UTF-8)

Matchmaking is automatic: the first connection waits, the second connection is paired with it. The first player gets White, the second gets Black.

## Message format

Every message is a JSON object with a `type` field.

- **Server → client** messages also include `"v"`, the protocol version (currently `1`).
- Clients should ignore unknown `type` values and unknown fields, so new features can be added without breaking old clients.

## Client → Server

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

### `waiting`

Connected, no opponent yet.

```json
{ "v": 1, "type": "waiting" }
```

### `start`

Opponent found, game begins.

```json
{ "v": 1, "type": "start", "color": "white", "fen": "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1" }
```

| Field | Type | Description |
|---|---|---|
| `color` | `"white"` \| `"black"` | Your color |
| `fen` | string | Initial position |

### `move`

Sent to **both** players after every accepted move.

```json
{ "v": 1, "type": "move", "uci": "e2e4", "fen": "...", "over": false, "result": null }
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
{ "v": 1, "type": "error", "message": "illegal move" }
```

### `opponent_left`

The opponent disconnected. The game is removed from the server.

```json
{ "v": 1, "type": "opponent_left" }
```

## Example session

```
C1 -> connect
S  -> C1: {"v":1,"type":"waiting"}
C2 -> connect
S  -> C1: {"v":1,"type":"start","color":"white","fen":"..."}
S  -> C2: {"v":1,"type":"start","color":"black","fen":"..."}
C1 -> S : {"type":"move","uci":"e2e4"}
S  -> C1, C2: {"v":1,"type":"move","uci":"e2e4","fen":"...","over":false,"result":null}
C2 -> S : {"type":"move","uci":"e7e5"}
S  -> C1, C2: {"v":1,"type":"move","uci":"e7e5","fen":"...","over":false,"result":null}
```

## Versioning rules

- Adding a new message `type` or a new optional field: **no version bump**.
- Renaming/removing a field or changing its meaning: bump `v`.

## Planned (not implemented yet)

`resign`, `draw_offer`, game clock, authentication token (`/ws?token=...`), spectating.