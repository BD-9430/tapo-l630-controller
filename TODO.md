# TODO — Tapo L630 Controller

Generated automatically. Items marked `[x]` are done, `[ ]` are pending.

---

## ✅ Completed

- [x] Remove Fade effect (backend + frontend)
- [x] Uniform button height (32px, `min-width: 92px`) via `shared.css`
- [x] `shared.css` design system shared across index, docs, credits
- [x] Rainbow buttons animated with CSS gradient (`btn-rainbow` class)
- [x] `cursor: pointer` on all interactive elements globally (shared.css)
- [x] Inline bulb rename — double-click card name → `contenteditable` → `PATCH /api/devices/{id}`
- [x] Add bulb at runtime — form at bottom of index → `POST /api/devices`
- [x] Delete bulb at runtime — 🗑 icon per card → `DELETE /api/devices/{id}`
- [x] `save_config()` persists all changes to `config.yaml` immediately
- [x] docs.html and credits.html updated to use `shared.css` + consistent header classes

---

## 🔲 Pending / Nice-to-have

- [ ] **Change bulb IP from the UI** — The `PATCH /api/devices/{id}` backend already supports `ip` updates, but the frontend only exposes name editing. Add an "Edit IP" button or expand the rename UI to also show the IP field (e.g., a small settings popover per card).

- [ ] **Bulb reorder** — Drag-and-drop card reordering that also reorders `config.yaml`. Requires a drag-and-drop library or native HTML5 Drag API + a `PUT /api/devices/reorder` endpoint.

- [ ] **WebSocket live updates** — Currently the UI polls every 6 seconds. Replace with a `GET /api/ws` WebSocket endpoint broadcasting device state changes in real time (reduces latency and HTTP overhead).

- [ ] **Per-device speed slider for Rainbow** — The `_effect_rainbow` backend accepts a `speed` parameter but the UI always sends `{speed: 1}`. Add a speed slider to the effects row.

- [ ] **Docs page: document new PATCH/POST/DELETE endpoints** — The API reference table in `docs.html` is missing the three new device management endpoints. Add rows with PATCH/POST/DELETE badges.

- [ ] **Auth token setup UI** — Currently, `API_TOKEN` must be set in `.env` manually. Add a setup screen (first-run) or a `localStorage`-based token input in the UI header.

- [ ] **Mobile responsive nav** — On small screens the header nav buttons overflow. Add a hamburger menu or collapse to icons below ~480px.
