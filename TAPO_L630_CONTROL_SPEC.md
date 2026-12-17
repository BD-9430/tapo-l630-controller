# Specification — Tapo L630 Light Bulb Controller

This specification document describes the requirements, design constraints, and REST API contract for the Tapo L630 Controller service.

## 1. Goal

Build a self-hosted, lightweight local service that allows controlling **TP-Link Tapo L630** (GU10 RGB spots), **L530**, and **L535** smart light bulbs from:

- A local web interface (PC/mobile browser),
- A Stream Deck (or simple HTTP triggers),
- Terminal scripts (cURL, Python, etc.).

## 2. Hardware Context

- **Model:** Tapo L630 (GU10 spot, RGB color + tunable white, ~16M colors).
  L530 and L535 share the same underlying driver/handler (`ColorLightHandler`).
- **Connectivity:** 2.4 GHz Wi-Fi. Bulbs must reside on the **same local network** as the host machine.
- **Bulb Prerequisite:** The **"Third-Party Compatibility" / "Third-Party Integrations"** option must be enabled in the official Tapo app for each bulb, otherwise local encrypted requests will fail (`Forbidden`).
- **Network IP:** Static DHCP reservations are recommended in your router settings to prevent IP changes across reboots.

## 3. Design Constraints

- **Single-command deployment:** Zero frontend build steps (no Node.js/npm). A simple `pip install -r requirements.txt` followed by `uvicorn app:app` is all that's required.
- **Single-page Web UI:** A dark-mode glassmorphism interface with zero registration/login required.
- **REST API:** Standard JSON payloads compatible with any HTTP client (cURL, Stream Deck, Webhooks).
- **Zero Cloud Dependency:** 100% local communication over your Wi-Fi network.

## 4. Technical Stack

- **Framework:** Python 3.10+ with **FastAPI** & **Uvicorn**.
- **Library:** [`tapo`](https://pypi.org/project/tapo/) PyPI package (Async Python library with Rust PyO3 bindings by Mihai Dinculescu).

## 5. REST API Summary

- `GET /api/devices`: List all configured bulbs and current state.
- `POST /api/devices`: Add a new bulb at runtime.
- `PATCH /api/devices/{id}`: Rename or update IP of a bulb at runtime.
- `DELETE /api/devices/{id}`: Remove a bulb at runtime.
- `POST /api/devices/{id}/power`: Turn a bulb on/off.
- `POST /api/devices/{id}/color`: Set hue, saturation, or brightness.
- `POST /api/devices/{id}/effect/rainbow`: Start rainbow loop.
- `POST /api/devices/{id}/effect/stop`: Stop active effect.
- `POST /api/all/power`: Turn all bulbs on/off.
- `POST /api/all/color`: Set global color/brightness.
- `POST /api/all/effect/rainbow`: Start rainbow loop on all bulbs.
