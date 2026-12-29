# Browser demo (FR-44)

Static page: `static/demo/index.html`.

## CDN pins (npm, implementation day)

| Package | Version | CDN |
|---|---|---|
| yjs | 13.6.27 | `https://cdn.jsdelivr.net/npm/yjs@13.6.27/+esm` |
| y-websocket | 3.0.0 | `https://cdn.jsdelivr.net/npm/y-websocket@3.0.0/+esm` |

## Limitations (D12)

JS y-websocket compatibility with this server is **best-effort**. Acceptance tests use Python pycrdt clients only. If the CDN client cannot sync, use `redline_room.devtools.client` / pytest support client.
