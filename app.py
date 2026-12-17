"""
Tapo L630/L530/L535 Controller — FastAPI Backend
=================================================
Run: uvicorn app:app --host 0.0.0.0 --port 8000 --reload
"""

import asyncio
import logging
import os
import time
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, Optional

import yaml
from dotenv import load_dotenv
from fastapi import Depends, FastAPI, HTTPException, Request, status
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from tapo import ApiClient

# ---------------------------------------------------------------------------
# Configuration & logging
# ---------------------------------------------------------------------------

load_dotenv()

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
log = logging.getLogger(__name__)

TAPO_EMAIL = os.getenv("TAPO_EMAIL") or os.getenv("TAPO_USERNAME", "")
TAPO_PASSWORD = os.getenv("TAPO_PASSWORD", "")
API_TOKEN = os.getenv("API_TOKEN", "").strip() or None  # None = auth disabled

CONFIG_PATH = Path("config.yaml")

# ---------------------------------------------------------------------------
# Config Loading
# ---------------------------------------------------------------------------


def load_config() -> list[dict]:
    if not CONFIG_PATH.exists():
        log.warning("config.yaml not found — no bulbs configured.")
        return []
    with CONFIG_PATH.open(encoding="utf-8") as f:
        data = yaml.safe_load(f) or {}
    return data.get("devices", [])


# ---------------------------------------------------------------------------
# Global State: Effect tasks & Tapo clients
# ---------------------------------------------------------------------------

# { device_id: asyncio.Task }
_effect_tasks: dict[str, asyncio.Task] = {}

# { device_id: handler } — lazy connection on first request
_device_handles: dict[str, Any] = {}

# Config loaded at startup
DEVICES: list[dict] = []

# Shared Tapo API Client
_api_client: Optional[ApiClient] = None


def get_api_client() -> ApiClient:
    global _api_client
    if _api_client is None:
        if not TAPO_EMAIL or not TAPO_PASSWORD:
            raise RuntimeError(
                "TAPO_EMAIL and TAPO_PASSWORD must be defined in your .env file"
            )
        _api_client = ApiClient(TAPO_EMAIL, TAPO_PASSWORD)
    return _api_client


async def get_device_handle(device_id: str) -> Any:
    """Returns the bulb handle, connecting if necessary."""
    if device_id not in _device_handles:
        device_conf = next((d for d in DEVICES if d["id"] == device_id), None)
        if device_conf is None:
            raise HTTPException(status_code=404, detail=f"Bulb '{device_id}' not found")
        client = get_api_client()
        try:
            _device_handles[device_id] = await client.l530(device_conf["ip"])
        except Exception as e:
            raise HTTPException(
                status_code=503,
                detail=f"Unable to connect to '{device_id}' ({device_conf['ip']}): {e}",
            )
    return _device_handles[device_id]


def invalidate_handle(device_id: str):
    """Invalidates cached handle to force reconnection."""
    _device_handles.pop(device_id, None)


# ---------------------------------------------------------------------------
# Lifespan
# ---------------------------------------------------------------------------


@asynccontextmanager
async def lifespan(app: FastAPI):
    global DEVICES
    DEVICES = load_config()
    log.info("Configured bulbs: %s", [d["id"] for d in DEVICES])
    yield
    # Cancel all running effect tasks
    for task in _effect_tasks.values():
        task.cancel()
    await asyncio.gather(*_effect_tasks.values(), return_exceptions=True)


# ---------------------------------------------------------------------------
# FastAPI Application
# ---------------------------------------------------------------------------

app = FastAPI(title="Tapo L630 Controller", lifespan=lifespan)


# ---------------------------------------------------------------------------
# Optional Auth Dependency
# ---------------------------------------------------------------------------


async def check_auth(request: Request):
    if API_TOKEN is None:
        return  # Auth disabled
    auth = request.headers.get("Authorization", "")
    if not auth.startswith("Bearer ") or auth[7:] != API_TOKEN:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing authentication token",
            headers={"WWW-Authenticate": "Bearer"},
        )


# ---------------------------------------------------------------------------
# Pydantic Models
# ---------------------------------------------------------------------------


class PowerBody(BaseModel):
    on: bool


class ColorBody(BaseModel):
    hue: Optional[int] = None          # 0-360
    saturation: Optional[int] = None   # 1-100
    brightness: Optional[int] = None   # 1-100


class DeviceUpdateBody(BaseModel):
    """Partial update: rename or change IP of an existing device."""
    name: Optional[str] = None
    ip: Optional[str] = None


class DeviceCreateBody(BaseModel):
    """Payload to register a new device at runtime."""
    id: str
    name: str
    ip: str


class RainbowParams(BaseModel):
    speed: float = 1.0   # revolutions/minute


class PoliceParams(BaseModel):
    speed: float = 1.0   # flash rate multiplier


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

MAX_FPS = 3  # max 3 updates/s to avoid overloading the firmware
MIN_SLEEP = 1.0 / MAX_FPS


def save_config():
    """Persist current DEVICES list to config.yaml."""
    with CONFIG_PATH.open("w", encoding="utf-8") as f:
        yaml.dump({"devices": DEVICES}, f, default_flow_style=False, allow_unicode=True)
    log.info("config.yaml saved — %d device(s)", len(DEVICES))


async def get_json_body(request: Request) -> dict:
    """Safely parse the JSON body of a request (handles empty bodies)."""
    if not request.headers.get("content-type", "").startswith("application/json"):
        return {}
    try:
        body = await request.body()
        if not body or not body.strip():
            return {}
        import json
        return json.loads(body)
    except Exception:
        return {}


async def _safe_call(device_id: str, func):
    """Executes async func(handle) on a bulb, reconnecting if needed."""
    for attempt in range(2):
        try:
            handle = await get_device_handle(device_id)
            return await func(handle)
        except HTTPException:
            raise
        except Exception as e:
            invalidate_handle(device_id)
            if attempt == 1:
                raise HTTPException(
                    status_code=503,
                    detail=f"Error on '{device_id}': {e}",
                )
            log.warning("Error on '%s', attempting reconnect: %s", device_id, e)


async def get_device_state(device_id: str) -> dict:
    """Returns current bulb state, or unreachable state on error."""
    device_conf = next((d for d in DEVICES if d["id"] == device_id), None)
    if device_conf is None:
        return {"id": device_id, "reachable": False}
    try:
        handle = await get_device_handle(device_id)
        info = await handle.get_device_info()
        return {
            "id": device_id,
            "name": device_conf["name"],
            "ip": device_conf["ip"],
            "reachable": True,
            "on": info.device_on,
            "brightness": info.brightness,
            "hue": info.hue,
            "saturation": info.saturation,
            "color_temp": info.color_temp,
            "effect_active": device_id in _effect_tasks and not _effect_tasks[device_id].done(),
        }
    except Exception as e:
        log.debug("get_device_state '%s' failed: %s", device_id, e)
        invalidate_handle(device_id)
        return {
            "id": device_id,
            "name": device_conf.get("name", device_id),
            "ip": device_conf.get("ip", ""),
            "reachable": False,
            "effect_active": False,
        }


def stop_effect(device_id: str):
    """Cancels and removes active effect task for a bulb."""
    task = _effect_tasks.pop(device_id, None)
    if task and not task.done():
        task.cancel()


# ---------------------------------------------------------------------------
# Server-side Effects
# ---------------------------------------------------------------------------


async def _effect_rainbow(device_id: str, speed: float, start_time: Optional[float] = None):
    """Continuous hue cycle loop synchronized across all bulbs via wall-clock time."""
    if start_time is None:
        start_time = time.time()

    # 1 revolution (360 degrees) = 60s at speed 1.0 -> 6 degrees per second
    deg_per_sec = speed * 6.0

    while True:
        try:
            elapsed = time.time() - start_time
            current_hue = int((elapsed * deg_per_sec) % 360)

            handle = await get_device_handle(device_id)
            await handle.set_hue_saturation(current_hue, 100)
        except asyncio.CancelledError:
            break
        except Exception as e:
            log.warning("Rainbow effect on '%s' interrupted, reconnecting: %s", device_id, e)
            invalidate_handle(device_id)
            await asyncio.sleep(1.0)
            continue
async def _effect_police(device_id: str, speed: float, start_time: Optional[float] = None, offset: int = 0):
    """Police strobe effect (alternating Red & Blue) with stable connection and zero session drops."""
    if start_time is None:
        start_time = time.time()

    # Flip interval in seconds (0.35s per color switch)
    interval = 0.35 / max(0.1, speed)
    last_hue = None

    while True:
        try:
            elapsed = time.time() - start_time
            step = int(elapsed / interval) + offset

            # Alternate between Red (hue 0) and Blue (hue 240)
            hue = 0 if (step % 2 == 0) else 240

            # Only send network packet when hue actually flips to avoid session drops
            if hue != last_hue:
                handle = await get_device_handle(device_id)
                await handle.set_hue_saturation(hue, 100)
                last_hue = hue
        except asyncio.CancelledError:
            break
        except Exception as e:
            log.warning("Police effect on '%s' network hiccup: %s", device_id, e)
            invalidate_handle(device_id)
            await asyncio.sleep(1.0)
            continue
        await asyncio.sleep(MIN_SLEEP)


EFFECT_HANDLERS = {
    "rainbow": _effect_rainbow,
    "police": _effect_police,
}


async def start_effect(device_id: str, effect_name: str, params: dict, start_time: Optional[float] = None, offset: int = 0) -> dict:
    """Start an effect, cancelling any active one first."""
    if effect_name not in EFFECT_HANDLERS:
        raise HTTPException(status_code=400, detail=f"Unknown effect: '{effect_name}'. Available: {list(EFFECT_HANDLERS)}")
    stop_effect(device_id)

    if effect_name == "rainbow":
        p = RainbowParams(**params)
        coro = _effect_rainbow(device_id, p.speed, start_time=start_time)
    elif effect_name == "police":
        p = PoliceParams(**params)
        coro = _effect_police(device_id, p.speed, start_time=start_time, offset=offset)

    task = asyncio.create_task(coro, name=f"effect-{device_id}-{effect_name}")
    _effect_tasks[device_id] = task
    return {"status": "started", "device_id": device_id, "effect": effect_name}


# ---------------------------------------------------------------------------
# API Routes — Individual Devices
# ---------------------------------------------------------------------------


@app.get("/api/devices", dependencies=[Depends(check_auth)])
async def list_devices():
    """List all configured bulbs with their current state."""
    states = await asyncio.gather(*[get_device_state(d["id"]) for d in DEVICES])
    return {"devices": list(states)}


@app.post("/api/devices", dependencies=[Depends(check_auth)])
async def add_device(body: DeviceCreateBody):
    """Add a new device at runtime and persist it to config.yaml."""
    if any(d["id"] == body.id for d in DEVICES):
        raise HTTPException(status_code=409, detail=f"Device '{body.id}' already exists")
    new_device = {"id": body.id, "name": body.name, "ip": body.ip}
    DEVICES.append(new_device)
    save_config()
    log.info("Device added: %s (%s)", body.name, body.ip)
    return {"status": "ok", "device": new_device}


@app.patch("/api/devices/{device_id}", dependencies=[Depends(check_auth)])
async def update_device(device_id: str, body: DeviceUpdateBody):
    """Rename or change the IP of an existing device and persist to config.yaml."""
    device = next((d for d in DEVICES if d["id"] == device_id), None)
    if not device:
        raise HTTPException(status_code=404, detail=f"Device '{device_id}' not found")
    if body.name is not None:
        device["name"] = body.name
    if body.ip is not None:
        device["ip"] = body.ip
        invalidate_handle(device_id)  # force reconnection with the new IP
    save_config()
    log.info("Device '%s' updated: %s", device_id, body.dict(exclude_none=True))
    return {"status": "ok", "device": device}


@app.delete("/api/devices/{device_id}", dependencies=[Depends(check_auth)])
async def delete_device(device_id: str):
    """Remove a device from the config at runtime."""
    global DEVICES
    device = next((d for d in DEVICES if d["id"] == device_id), None)
    if not device:
        raise HTTPException(status_code=404, detail=f"Device '{device_id}' not found")
    stop_effect(device_id)
    invalidate_handle(device_id)
    DEVICES = [d for d in DEVICES if d["id"] != device_id]
    save_config()
    log.info("Device '%s' removed", device_id)
    return {"status": "ok"}


@app.get("/api/devices/{device_id}/state", dependencies=[Depends(check_auth)])
async def get_state(device_id: str):
    """State of a specific bulb."""
    if not any(d["id"] == device_id for d in DEVICES):
        raise HTTPException(status_code=404, detail=f"Bulb '{device_id}' not found")
    return await get_device_state(device_id)


@app.post("/api/devices/{device_id}/power", dependencies=[Depends(check_auth)])
async def set_power(device_id: str, body: PowerBody):
    """Turns a bulb on or off."""
    if body.on:
        await _safe_call(device_id, lambda h: h.on())
    else:
        stop_effect(device_id)
        await _safe_call(device_id, lambda h: h.off())
    return {"status": "ok", "on": body.on}


@app.post("/api/devices/{device_id}/color", dependencies=[Depends(check_auth)])
async def set_color(device_id: str, body: ColorBody):
    """Sets color or brightness of a bulb."""
    async def _apply(handle):
        if body.hue is not None and body.saturation is not None:
            stop_effect(device_id)
            hue = max(0, min(360, body.hue))
            sat = max(1, min(100, body.saturation))
            await handle.set_hue_saturation(hue, sat)
        if body.brightness is not None:
            br = max(1, min(100, body.brightness))
            await handle.set_brightness(br)
    await _safe_call(device_id, _apply)
    return {"status": "ok"}


@app.post("/api/devices/{device_id}/effect/stop", dependencies=[Depends(check_auth)])
async def stop_device_effect(device_id: str):
    """Stops active effect on a bulb."""
    stop_effect(device_id)
    return {"status": "stopped", "device_id": device_id}


@app.post("/api/devices/{device_id}/effect/{effect_name}", dependencies=[Depends(check_auth)])
async def start_device_effect(device_id: str, effect_name: str, request: Request):
    """Starts an effect on a bulb."""
    if not any(d["id"] == device_id for d in DEVICES):
        raise HTTPException(status_code=404, detail=f"Bulb '{device_id}' not found")
    params = await get_json_body(request)
    return await start_effect(device_id, effect_name, params)


# ---------------------------------------------------------------------------
# API Routes — All Devices
# ---------------------------------------------------------------------------


@app.post("/api/all/power", dependencies=[Depends(check_auth)])
async def all_power(body: PowerBody):
    """Turns all bulbs on or off."""
    async def _power(d):
        try:
            if body.on:
                await _safe_call(d["id"], lambda h: h.on())
            else:
                stop_effect(d["id"])
                await _safe_call(d["id"], lambda h: h.off())
            return {"id": d["id"], "status": "ok"}
        except Exception as e:
            return {"id": d["id"], "status": "error", "detail": str(e)}

    results = await asyncio.gather(*[_power(d) for d in DEVICES])
    return {"results": list(results)}


@app.post("/api/all/color", dependencies=[Depends(check_auth)])
async def all_color(body: ColorBody):
    """Applies color/brightness to all bulbs."""
    async def _color(d):
        try:
            async def _apply(handle):
                if body.hue is not None and body.saturation is not None:
                    stop_effect(d["id"])
                    hue = max(0, min(360, body.hue))
                    sat = max(1, min(100, body.saturation))
                    await handle.set_hue_saturation(hue, sat)
                if body.brightness is not None:
                    br = max(1, min(100, body.brightness))
                    await handle.set_brightness(br)
            await _safe_call(d["id"], _apply)
            return {"id": d["id"], "status": "ok"}
        except Exception as e:
            return {"id": d["id"], "status": "error", "detail": str(e)}

    results = await asyncio.gather(*[_color(d) for d in DEVICES])
    return {"results": list(results)}


@app.post("/api/all/effect/{effect_name}", dependencies=[Depends(check_auth)])
async def all_effect(effect_name: str, request: Request):
    """Starts an effect on all bulbs simultaneously with identical start timestamp."""
    params = await get_json_body(request)
    shared_start_time = time.time()

    results = await asyncio.gather(
        *[
            start_effect(
                d["id"],
                effect_name,
                params,
                start_time=shared_start_time,
                offset=idx if effect_name == "police" else 0
            )
            for idx, d in enumerate(DEVICES)
        ],
        return_exceptions=True,
    )
    return {
        "results": [
            r if not isinstance(r, Exception) else {"status": "error", "detail": str(r)}
            for r in results
        ]
    }


# ---------------------------------------------------------------------------
# Static Frontend
# ---------------------------------------------------------------------------

STATIC_DIR = Path("static")
STATIC_DIR.mkdir(exist_ok=True)

app.mount("/static", StaticFiles(directory="static"), name="static")


@app.get("/", include_in_schema=False)
async def root():
    index = STATIC_DIR / "index.html"
    if not index.exists():
        raise HTTPException(status_code=503, detail="Frontend unavailable (static/index.html not found)")
    return FileResponse(str(index))


@app.get("/docs", include_in_schema=False)
async def docs():
    docs_file = STATIC_DIR / "docs.html"
    if not docs_file.exists():
        raise HTTPException(status_code=503, detail="Documentation unavailable (static/docs.html not found)")
    return FileResponse(str(docs_file))


@app.get("/credits", include_in_schema=False)
async def credits_page():
    credits_file = STATIC_DIR / "credits.html"
    if not credits_file.exists():
        raise HTTPException(status_code=503, detail="Credits page unavailable (static/credits.html not found)")
    return FileResponse(str(credits_file))


# ---------------------------------------------------------------------------
# Direct Entry Point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app:app", host="0.0.0.0", port=8000, reload=True)
