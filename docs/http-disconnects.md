# Browser disconnects during helper responses

Closing, refreshing or cancelling a browser request can abort the loopback connection while the helper is sending JSON or response headers. Windows may report `ConnectionAbortedError` with error 10053. This ends that browser request; it does not establish that an account action failed.

`local_http.send_json` serializes before entering its transport guard. Only `ConnectionAbortedError`, `ConnectionResetError` and `BrokenPipeError` during output are treated as ordinary peer disconnects. The affected connection closes without a second response or retry. JSON serialization, preference storage and unrelated I/O failures remain visible. Static copying and the operation-log stream retain their existing disconnect handling.

The output adapter installs at startup and through the normal idle feature-update hook. It changes no account jobs, sessions, pending reconciliation records or time-change requests. A feature update is not requested during an active account run.

The daily-reset routes check GET and POST delegate chains independently. An outer adapter no longer causes both routes to be wrapped again. Already-reachable routes, origin/nonce guards and unrelated adapters are retained; old closure chains are not rewritten while the server is running.

Regression coverage includes all three disconnect types at headers and body, propagation of genuine errors, repeated feature installation, host/origin/nonce checks, and a real TCP reset followed by a successful health request. These fixtures use synthetic HTTP state and never contact the live helper or game.
