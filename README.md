# 💡 Tapo L630 Local Controller

[![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/downloads/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.100+-green.svg)](https://fastapi.tiangolo.com/)
[![License: Non-Commercial](https://img.shields.io/badge/License-Non--Commercial%20%2B%20Tapo%20Exception-orange.svg)](LICENSE)

A self-hosted, lightweight, and modern **FastAPI** web service to locally control **TP-Link Tapo L630** (GU10 RGB spots) as well as **L530** and **L535** smart light bulbs.

Designed for instant local responsiveness, Stream Deck integration, web dashboards, and home automation scripts without relying on external cloud services.

---

## ✨ Features

- ⚡ **100% Local Control & Zero Cloud:** Commands are transmitted directly over your local Wi-Fi network via encrypted Tapo device protocols.
- 🎨 **Unified Modern Web UI:** Dark mode glassmorphism dashboard with responsive controls for power, hue, saturation, and brightness.
- ☀️ **Global & Individual Controls:** Power all bulbs, adjust global brightness (1–100%), and trigger global color presets or dynamic effects simultaneously.
- ⛏️ **Curated Color Swatches:** 23 vivid, pre-calibrated color presets (Red, Emerald, Diamond, Amethyst, Gold, Cyan, etc.) with instant HSV transformation.
- 🌈 **Server-Side Dynamic Effects:** Continuous `rainbow` hue loop and smooth `fade` color transitions executed via async server loops.
- 🔄 **Auto Session Recovery:** Automatically catches `SESSION_TIMEOUT` disconnections and re-authenticates without dropping UI state.
- 📚 **Built-in Docs & Credits Pages:** Interactive documentation page accessible at `/docs` and open-source acknowledgments at `/credits`.

---

## 🚀 Quick Start

### 1. Installation

Clone the repository and install dependencies:

```bash
git clone https://github.com/your-username/tapo-l630-controller.git
cd tapo-l630-controller
pip install -r requirements.txt
```

### 2. Environment Configuration (`.env`)

Copy the example environment file and enter your TP-Link Tapo credentials (the same account used in the official mobile app):

```bash
cp .env.example .env
```

Edit `.env`:

```env
TAPO_EMAIL=your.email@example.com
TAPO_PASSWORD=your_tapo_password
API_TOKEN=  # Optional: token to secure API endpoints
```

### 3. Bulbs Configuration (`config.yaml`)

Copy the example configuration file and add your Tapo light bulbs:

```bash
cp config.example.yaml config.yaml
```

Edit `config.yaml`:

```yaml
devices:
  - id: desk
    name: DESK
    ip: 192.168.1.177

  - id: hallway
    name: HALLWAY
    ip: 192.168.1.168

  - id: bed
    name: BED
    ip: 192.168.1.21
```

> 💡 **Tip:** Set static DHCP reservations in your router settings so bulb IP addresses do not change after router reboots.

### 4. Run the Server

Start the application using Uvicorn:

```bash
uvicorn app:app --host 0.0.0.0 --port 8000 --reload
```

Open your browser and navigate to:
- 🏠 **UI Controller:** `http://localhost:8000/`
- 📚 **Documentation:** `http://localhost:8000/docs`
- ⭐ **Credits:** `http://localhost:8000/credits`

---

## 🔌 REST API Contract

All endpoints accept and return JSON payloads.

| Method | Endpoint | Payload | Description |
|---|---|---|---|
| `GET` | `/api/devices` | — | List all bulbs with state (on/off, color, brightness, reachability) |
| `GET` | `/api/devices/{id}/state` | — | Get state of a specific bulb |
| `POST` | `/api/devices/{id}/power` | `{"on": bool}` | Turn a specific bulb on or off |
| `POST` | `/api/devices/{id}/color` | `{"hue": int, "saturation": int, "brightness": int}` | Apply color/brightness to a specific bulb |
| `POST` | `/api/devices/{id}/effect/{name}` | `{...params}` | Start a dynamic effect (`rainbow`, `fade`) |
| `POST` | `/api/devices/{id}/effect/stop` | — | Stop active effect on a bulb |
| `POST` | `/api/all/power` | `{"on": bool}` | Turn all bulbs on or off |
| `POST` | `/api/all/color` | `{"hue": int, "brightness": int}` | Set global color or brightness for all bulbs |
| `POST` | `/api/all/effect/{name}` | `{...params}` | Start an effect on all bulbs |

### cURL Example

```bash
# Set all bulbs to 75% brightness
curl -X POST http://localhost:8000/api/all/color \
  -H "Content-Type: application/json" \
  -d '{"brightness": 75}'

# Set desk light to Diamond color
curl -X POST http://localhost:8000/api/devices/desk/color \
  -H "Content-Type: application/json" \
  -d '{"hue": 172, "saturation": 76, "brightness": 73}'
```

---

## 🛠️ Troubleshooting & Prerequisites

1. **Third-Party Compatibility Option:**  
   In the official **Tapo** mobile app, go to *Device Settings* for each bulb and ensure **"Third-Party Compatibility" / "Third-Party Integrations"** is enabled. Otherwise, local requests will fail with `Unauthorized` or `Forbidden`.
2. **Wi-Fi Coverage:**  
   Bulbs communicate via 2.4 GHz Wi-Fi. Ensure adequate Wi-Fi coverage near each fixture.

---

## ⭐ Credits & Acknowledgments

### Vibecoding Collaboration
This project was co-architected and built through **vibecoding** — an interactive high-speed pair programming session between **pokameni** and **Antigravity** (AI Coding Assistant by Google DeepMind).

### Open-Source Projects
- [`tapo`](https://github.com/mihai-dinculescu/tapo) by Mihai Dinculescu – Async Python library (Rust PyO3 bindings) for TP-Link Tapo devices.
- [FastAPI](https://fastapi.tiangolo.com/) – Modern Web framework for Python.
- [Uvicorn](https://www.uvicorn.org/) – Lightning-fast ASGI server.
- [Pydantic](https://docs.pydantic.dev/) – Data validation.
- [Inter Font](https://rsms.me/inter/) by Rasmus Andersson.

### ⚠ Disclaimer
I am not a developper. The best word you can use to describe me is a script kiddie or bad vibecoder. Since I don't know any shit with developement, some features might been bugged OR not secured correctly. If you do care a little with this project, just help me, please.

---

## 📄 License

This project is licensed under a **Custom Non-Commercial License** with an explicit exception for **TP-Link / Tapo**:
- ❌ **Non-Commercial Use:** Free for personal, hobby, and educational use. Commercial use or resale by third parties is strictly prohibited.
- ✅ **TP-Link / Tapo Exception:** TP-Link Corporation Limited, TP-Link Systems Inc., and Tapo have unconditional, royalty-free rights to integrate or use this code commercially in their official software or devices.

See the full [`LICENSE`](LICENSE) file for details.
