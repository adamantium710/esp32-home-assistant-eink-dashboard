from __future__ import annotations

import json
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from fastapi import FastAPI, Header, HTTPException, Request, Response
from fastapi.responses import HTMLResponse, PlainTextResponse
from PIL import Image

from .ha import HomeAssistantClient, HomeAssistantError
from .icons import ICON_NAMES
from .protocol import Frame
from .rendering import render_dashboard
from .settings import MAX_POLL_INTERVAL_SECONDS, MIN_POLL_INTERVAL_SECONDS, Settings

app = FastAPI(title="Home Assistant E-Paper Renderer", version="1.0.0")
settings = Settings.from_env()
ha_client = HomeAssistantClient(settings.ha_url, settings.ha_token)
dashboard_config = settings.load_dashboard()
cached_frame: Frame | None = None
cached_snapshot: str | None = None
sequence = 0
force_refresh_requested = False
last_rendered_at: datetime | None = None
last_device_request_at: datetime | None = None


def _cache_path() -> Path:
    return settings.data_path / "frame.bin"


def _load_cached() -> Frame | None:
    path = _cache_path()
    if not path.exists():
        return None
    try:
        from .protocol import decode

        return decode(path.read_bytes())
    except (OSError, ValueError):
        return None


def _save_cached(frame: Frame) -> None:
    settings.data_path.mkdir(parents=True, exist_ok=True)
    path = _cache_path()
    temporary = path.with_suffix(".tmp")
    temporary.write_bytes(frame.encode())
    temporary.replace(path)


def _authorized(request: Request) -> bool:
    if not settings.device_token:
        return False
    return request.headers.get("authorization") == f"Bearer {settings.device_token}"


def _visible_entity_ids(config: dict) -> list[str]:
    entity_ids: set[str] = set()

    def add(value: object) -> None:
        if isinstance(value, str) and value:
            entity_ids.add(value)

    layout = config.get("layout")
    if isinstance(layout, dict) and isinstance(layout.get("blocks"), list):
        for block in layout["blocks"]:
            if not isinstance(block, dict):
                continue
            if block.get("hidden", False):
                continue
            kind = str(block.get("type", "text"))
            if kind in {"presence", "alert"}:
                for entity_id in block.get("entity_ids", []) or []:
                    add(entity_id)
            else:
                add(block.get("entity_id"))
    else:
        for key in ("weather_entity", "indoor_temperature_entity", "indoor_humidity_entity"):
            add(config.get(key))
        for key in ("presence_entities", "alert_entities", "status_entities"):
            for entity_id in config.get(key, []) or []:
                add(entity_id)
    return sorted(entity_ids)


def _snapshot_key(config: dict, states: dict, now: datetime) -> str:
    interval = max(60, settings.poll_interval_seconds)
    visible_states = {entity_id: states.get(entity_id) for entity_id in _visible_entity_ids(config)}
    return json.dumps(
        {"states": visible_states, "time_bucket": int(now.timestamp()) // interval},
        sort_keys=True,
        separators=(",", ":"),
        default=str,
    )


def _editor_authorized(request: Request) -> bool:
    if not settings.editor_token:
        return True
    return request.headers.get("authorization") == f"Bearer {settings.editor_token}"


def _require_editor(request: Request) -> None:
    if not _editor_authorized(request):
        raise HTTPException(status_code=401, detail="editor authentication required")


def _validate_dashboard(value: object) -> dict:
    if not isinstance(value, dict):
        raise HTTPException(status_code=400, detail="dashboard must be an object")
    dashboard = dict(value)
    if "title" in dashboard and not isinstance(dashboard["title"], str):
        raise HTTPException(status_code=400, detail="title must be a string")
    layout = dashboard.get("layout")
    if layout is not None:
        if not isinstance(layout, dict) or not isinstance(layout.get("blocks"), list):
            raise HTTPException(status_code=400, detail="layout.blocks must be a list")
        if len(layout["blocks"]) > 40:
            raise HTTPException(status_code=400, detail="layout has too many blocks")
        allowed = {"text", "entity", "weather", "presence", "alert", "divider", "image", "clock", "shape", "icon"}
        for block in layout["blocks"]:
            if not isinstance(block, dict):
                raise HTTPException(status_code=400, detail="each layout block must be an object")
            if str(block.get("type", "text")) not in allowed:
                raise HTTPException(status_code=400, detail="unsupported layout block type")
            for key in (
                "x",
                "y",
                "w",
                "h",
                "font_size",
                "label_font_size",
                "padding",
                "border_width",
                "line_width",
                "threshold",
                "icon_size",
                "icon_stroke",
                "corner_radius",
                "accent_width",
            ):
                if key in block and not isinstance(block[key], (int, float)):
                    raise HTTPException(status_code=400, detail=f"{key} must be numeric")
            if block.get("font_family", "sans") not in {
                "sans",
                "sans_condensed",
                "serif",
                "mono",
                "noto_sans",
                "noto_serif",
                "noto_mono",
                "display",
            }:
                raise HTTPException(status_code=400, detail="unsupported font family")
            if block.get("align", "left") not in {"left", "center", "right"}:
                raise HTTPException(status_code=400, detail="unsupported text alignment")
            if block.get("valign", "top") not in {"top", "middle", "bottom"}:
                raise HTTPException(status_code=400, detail="unsupported vertical alignment")
            if block.get("fit", "contain") not in {"contain", "cover", "stretch"}:
                raise HTTPException(status_code=400, detail="unsupported image fit")
            if block.get("card_style", "none") not in {"none", "outline", "underline", "accent", "filled"}:
                raise HTTPException(status_code=400, detail="unsupported card style")
            if block.get("icon_name", "auto") not in ICON_NAMES:
                raise HTTPException(status_code=400, detail="unsupported icon")
            image_data = block.get("image_data")
            if image_data is not None:
                if not isinstance(image_data, str) or not image_data.startswith("data:image/"):
                    raise HTTPException(status_code=400, detail="image_data must be an image data URL")
                if len(image_data) > 2_100_000:
                    raise HTTPException(status_code=400, detail="image is too large")
            entity_ids = block.get("entity_ids")
            if entity_ids is not None and (
                not isinstance(entity_ids, list) or not all(isinstance(item, str) for item in entity_ids)
            ):
                raise HTTPException(status_code=400, detail="entity_ids must be a list of strings")
    return dashboard


EDITOR_HTML = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>E-paper dashboard editor</title><style>
body{font:14px system-ui,sans-serif;margin:0;background:#eee;color:#111}main{display:flex;gap:18px;max-width:1100px;margin:20px auto;padding:0 16px;flex-wrap:wrap}section{background:#fff;padding:16px;border:1px solid #bbb;border-radius:8px}#left{width:420px}#right{flex:1;min-width:420px}canvas{width:400px;height:300px;border:1px solid #111;image-rendering:pixelated;max-width:100%}label{display:block;margin:8px 0 3px}input,select,button{font:inherit;padding:6px;box-sizing:border-box}input,select{width:100%}.row{display:grid;grid-template-columns:1fr 1fr;gap:8px}.block{border:1px solid #ccc;padding:8px;margin:8px 0}.block strong{display:block;margin-bottom:5px}.actions{display:flex;gap:8px;flex-wrap:wrap;margin-top:12px}button{cursor:pointer}.muted{color:#666}#saveStatus,#statusSummary{min-height:1.3em;margin-top:8px}.status-icon{font-size:22px;vertical-align:middle}.status-online{color:#16803c}.status-attention{color:#b35c00}.status-offline{color:#a11}
</style></head><body><main><section id="left"><h2>Dashboard layout</h2><div class="status-panel"><h3>Device status <span id="statusIcon" class="status-icon status-attention">●</span></h3><div id="statusSummary" class="muted">Checking status…</div><p id="nextRefresh" class="muted"></p><button onclick="manualRefresh()">Refresh now</button><label>Refresh window (seconds)<input id="refreshInterval" type="number" min="60" max="86400" step="60"></label><button onclick="saveRefreshWindow()">Save refresh window</button></div><label>Title<input id="title"></label><div id="blocks"></div><div class="actions"><button onclick="addText()">Add text</button><button onclick="addEntity()">Add entity</button><button onclick="save()">Save and publish</button></div><div id="saveStatus" class="muted"></div></section><section id="right"><h2>Current layout</h2><canvas id="currentPreview" width="400" height="300"></canvas><h2>Draft preview</h2><canvas id="preview" width="400" height="300"></canvas><p class="muted">The device receives the saved layout on its next poll.</p><h3>Available Home Assistant entities</h3><select id="entities" size="8" onchange="useSelected()"></select></section></main><script>
let dashboard={title:'Home',layout:{blocks:[]}};let savedDashboard={title:'Home',layout:{blocks:[]}};let entities=[];
const $=id=>document.getElementById(id);
let editorToken=sessionStorage.getItem('eink-editor-token')||'';
async function api(url,options={}){let headers={...(options.headers||{})};if(editorToken)headers.authorization='Bearer '+editorToken;let r=await fetch(url,{...options,headers});if(r.status===401&&!editorToken){let token=prompt('Editor token:');if(token){editorToken=token;sessionStorage.setItem('eink-editor-token',token);return api(url,options)}}return r}
function clone(value){return JSON.parse(JSON.stringify(value))}
async function load(){let c=await api('api/editor/config');if(!c.ok){$('saveStatus').textContent='Unable to load editor configuration.';return}dashboard=await c.json();savedDashboard=clone(dashboard);$('title').value=dashboard.title||'';renderBlocks();await loadEntities();await drawPreview('currentPreview',savedDashboard);preview();loadStatus();}
async function loadEntities(){let r=await api('api/editor/entities');if(!r.ok)return;entities=await r.json();$('entities').innerHTML=entities.map(e=>`<option value="${e.entity_id}">${e.entity_id} — ${e.name||e.state}</option>`).join('');}
function blocks(){dashboard.layout=dashboard.layout||{blocks:[]};dashboard.layout.blocks=dashboard.layout.blocks||[];return dashboard.layout.blocks}
function renderBlocks(){let root=$('blocks');root.innerHTML='';blocks().forEach((b,i)=>{let d=document.createElement('div');d.className='block';d.innerHTML=`<strong>${b.type||'text'} block</strong><div class="row"><label>X<input data-i="${i}" data-k="x" type="number" value="${b.x??10}"></label><label>Y<input data-i="${i}" data-k="y" type="number" value="${b.y??10}"></label><label>Width<input data-i="${i}" data-k="w" type="number" value="${b.w??180}"></label><label>Height<input data-i="${i}" data-k="h" type="number" value="${b.h??50}"></label></div><label>Label/text/entity<input data-i="${i}" data-k="${b.type==='text'?'text':'entity_id'}" value="${b.text||b.entity_id||''}"></label><button data-remove="${i}">Remove</button>`;root.appendChild(d)});root.querySelectorAll('input').forEach(x=>x.oninput=change);root.querySelectorAll('[data-remove]').forEach(x=>x.onclick=()=>{blocks().splice(Number(x.dataset.remove),1);renderBlocks();preview()});}
function change(e){let b=blocks()[Number(e.target.dataset.i)],k=e.target.dataset.k;let v=e.target.value;b[k]=['x','y','w','h'].includes(k)?Number(v):v;preview()}
function addText(){blocks().push({type:'text',text:'New text',x:10,y:10,w:180,h:50,font_size:16});renderBlocks();preview()}
function addEntity(){blocks().push({type:'entity',label:'Entity',entity_id:entities[0]?.entity_id||'',x:10,y:10,w:180,h:60,font_size:18});renderBlocks();preview()}
function useSelected(){let b=blocks().find(x=>x.type==='entity'&&!x.entity_id);if(b){b.entity_id=$('entities').value;renderBlocks();preview()}}
async function drawPreview(canvasId,config){let r=await api('api/editor/preview',{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify(config)});if(r.ok)$(canvasId).getContext('2d').drawImage(await createImageBitmap(await r.blob()),0,0)}
async function preview(){drawPreview('preview',dashboard)}
function formatTime(value){return value?new Date(value).toLocaleString():'not recorded'}
async function loadStatus(){let r=await api('api/editor/status');if(!r.ok)return;let s=await r.json();$('statusIcon').className='status-icon status-'+s.status;$('statusSummary').textContent='Overall: '+s.status+' · Home Assistant: '+s.ha_status+' · Device: '+s.device_status;$('nextRefresh').textContent=s.next_planned_refresh?'Next planned refresh: '+formatTime(s.next_planned_refresh):'Next planned refresh: waiting for the device to poll';$('refreshInterval').value=s.poll_interval_seconds}
async function manualRefresh(){let r=await api('api/editor/refresh',{method:'POST'});$('saveStatus').textContent=r.ok?'Manual refresh queued for the next device poll.':'Manual refresh request failed.';loadStatus()}
async function saveRefreshWindow(){let seconds=Number($('refreshInterval').value);let r=await api('api/editor/settings',{method:'PUT',headers:{'content-type':'application/json'},body:JSON.stringify({poll_interval_seconds:seconds})});$('saveStatus').textContent=r.ok?'Refresh window saved.':'Refresh window must be between 60 and 86400 seconds.';loadStatus()}
async function save(){dashboard.title=$('title').value;let r=await api('api/editor/config',{method:'PUT',headers:{'content-type':'application/json'},body:JSON.stringify(dashboard)});$('saveStatus').textContent=r.ok?'Saved and published.':'Save failed: '+await r.text();if(r.ok){savedDashboard=clone(dashboard);await drawPreview('currentPreview',savedDashboard);preview()}}
load();
setInterval(loadStatus,30000);
</script></body></html>"""

EDITOR_HTML = Path(__file__).with_name("editor.html").read_text(encoding="utf-8")


async def _get_frame() -> Frame:
    global cached_frame, cached_snapshot, sequence, force_refresh_requested, last_rendered_at
    try:
        states = await ha_client.fetch_states()
        now = datetime.now(ZoneInfo(settings.timezone))
        snapshot = _snapshot_key(dashboard_config, states, now)
        if cached_snapshot != snapshot or cached_frame is None or force_refresh_requested:
            sequence += 1
            cached_frame = render_dashboard(dashboard_config, states, now, sequence)
            cached_snapshot = snapshot
            force_refresh_requested = False
            last_rendered_at = now
            _save_cached(cached_frame)
        return cached_frame
    except HomeAssistantError:
        cached_frame = cached_frame or _load_cached()
        if cached_frame is not None:
            return cached_frame
        now = datetime.now(ZoneInfo(settings.timezone))
        return render_dashboard({"title": "Home Assistant unavailable"}, {}, now, 0)


@app.get("/healthz", response_class=PlainTextResponse)
async def healthz() -> str:
    cache_exists = cached_frame is not None or _cache_path().exists()
    return json.dumps(
        {
            "status": "ok" if settings.ha_token and settings.device_token else "misconfigured",
            "home_assistant_configured": bool(settings.ha_token),
            "device_auth_configured": bool(settings.device_token),
            "cached_frame": cache_exists,
        }
    )


def _iso(value: datetime | None) -> str | None:
    return value.isoformat() if value else None


@app.get("/api/editor/status")
async def editor_status(request: Request) -> dict:
    _require_editor(request)
    now = datetime.now(ZoneInfo(settings.timezone))
    try:
        await ha_client.fetch_states()
        ha_status = "online"
    except HomeAssistantError:
        ha_status = "offline"
    if last_device_request_at is None:
        device_status = "waiting"
        next_refresh = None
    else:
        age = (now - last_device_request_at).total_seconds()
        device_status = "online" if age <= max(settings.poll_interval_seconds * 2, 300) else "stale"
        next_refresh = last_device_request_at + timedelta(seconds=settings.poll_interval_seconds)
    overall = "online" if ha_status == "online" and device_status == "online" else "attention"
    return {
        "status": overall,
        "ha_status": ha_status,
        "device_status": device_status,
        "cached_frame": cached_frame is not None or _cache_path().exists(),
        "sequence": sequence,
        "last_rendered_at": _iso(last_rendered_at),
        "last_device_request_at": _iso(last_device_request_at),
        "next_planned_refresh": _iso(next_refresh),
        "poll_interval_seconds": settings.poll_interval_seconds,
        "manual_refresh_pending": force_refresh_requested,
    }


@app.post("/api/editor/refresh")
async def editor_refresh(request: Request) -> dict:
    global force_refresh_requested
    _require_editor(request)
    force_refresh_requested = True
    return {"status": "queued", "message": "The next device poll will receive a fresh frame."}


@app.put("/api/editor/settings")
async def update_editor_settings(request: Request) -> dict:
    global settings
    _require_editor(request)
    try:
        payload = await request.json()
        seconds = payload.get("poll_interval_seconds")
        if isinstance(seconds, bool):
            raise ValueError
        seconds = int(seconds)
        if not MIN_POLL_INTERVAL_SECONDS <= seconds <= MAX_POLL_INTERVAL_SECONDS:
            raise ValueError
    except (AttributeError, TypeError, ValueError) as exc:
        raise HTTPException(
            status_code=400,
            detail=f"poll_interval_seconds must be between {MIN_POLL_INTERVAL_SECONDS} and {MAX_POLL_INTERVAL_SECONDS}",
        ) from exc
    settings.save_poll_interval(seconds)
    settings = Settings(
        ha_url=settings.ha_url,
        ha_token=settings.ha_token,
        device_id=settings.device_id,
        device_token=settings.device_token,
        timezone=settings.timezone,
        poll_interval_seconds=seconds,
        config_path=settings.config_path,
        data_path=settings.data_path,
        editor_token=settings.editor_token,
    )
    return {"status": "saved", "poll_interval_seconds": seconds}


@app.get("/", response_class=HTMLResponse)
async def editor() -> str:
    return EDITOR_HTML


@app.get("/api/editor/config")
async def editor_config(request: Request) -> dict:
    _require_editor(request)
    return dashboard_config


@app.get("/api/editor/entities")
async def editor_entities(request: Request) -> list[dict]:
    _require_editor(request)
    try:
        states = await ha_client.fetch_states()
    except HomeAssistantError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    result = []
    for entity_id, item in sorted(states.items()):
        attributes = item.get("attributes", {}) or {}
        result.append(
            {
                "entity_id": entity_id,
                "domain": entity_id.split(".", 1)[0],
                "state": item.get("state"),
                "name": attributes.get("friendly_name", entity_id),
                "unit": attributes.get("unit_of_measurement"),
                "device_class": attributes.get("device_class"),
            }
        )
    return result


@app.put("/api/editor/config")
async def update_editor_config(request: Request) -> dict:
    global dashboard_config, cached_frame, cached_snapshot
    _require_editor(request)
    try:
        payload = await request.json()
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="request must contain JSON") from exc
    dashboard_config = _validate_dashboard(payload)
    settings.save_dashboard(dashboard_config)
    cached_frame = None
    cached_snapshot = None
    return {"status": "saved", "config": dashboard_config}


@app.post("/api/editor/preview")
async def editor_preview(request: Request) -> Response:
    _require_editor(request)
    try:
        payload = _validate_dashboard(await request.json())
        states = await ha_client.fetch_states()
    except HomeAssistantError:
        states = {}
    now = datetime.now(ZoneInfo(settings.timezone))
    frame = render_dashboard(payload, states, now, 0)
    image = Image.new("1", (400, 300), 1)
    pixels = image.load()
    for index, byte in enumerate(frame.payload):
        base_x = (index % 50) * 8
        y = index // 50
        for bit in range(8):
            pixels[base_x + bit, y] = 0 if byte & (1 << (7 - bit)) else 1
    from io import BytesIO

    output = BytesIO()
    image.save(output, format="PNG")
    return Response(content=output.getvalue(), media_type="image/png", headers={"Cache-Control": "no-store"})


@app.get("/v1/devices/{device_id}/frame")
async def frame(
    request: Request,
    device_id: str,
    if_none_match: str | None = Header(default=None),
) -> Response:
    global last_device_request_at
    if device_id != settings.device_id or not _authorized(request):
        raise HTTPException(status_code=401, detail="unauthorized")
    last_device_request_at = datetime.now(ZoneInfo(settings.timezone))
    current = await _get_frame()
    if if_none_match == current.etag:
        return Response(
            status_code=304,
            headers={"ETag": current.etag, "X-Refresh-Interval-Seconds": str(settings.poll_interval_seconds)},
        )
    return Response(
        content=current.encode(),
        media_type="application/vnd.eink.epd1",
        headers={
            "ETag": current.etag,
            "X-Frame-Width": "400",
            "X-Frame-Height": "300",
            "X-Refresh-Interval-Seconds": str(settings.poll_interval_seconds),
        },
    )
