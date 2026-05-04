from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
import yaml
import os
from .power_and_health import send_wol_packet, shutdown_workstation, get_workstation_status
import datetime
import asyncio

app = FastAPI()

# Mount static files (like index.html)
app.mount("/static", StaticFiles(directory="static"), name="static")

# Templates for rendering HTML
templates = Jinja2Templates(directory="static")

# Load configuration
CONFIG_PATH = os.getenv("CONFIG_PATH", "config.yaml")
try:
    with open(CONFIG_PATH, 'r') as f:
        config = yaml.safe_load(f)
except FileNotFoundError:
    print(f"Configuration file not found at {CONFIG_PATH}")
    config = {}

# Global state for idle management
last_activity_timestamp = datetime.datetime.now()
auto_shutdown_enabled = config.get("app", {}).get("auto_shutdown_enabled", True)

@app.on_event("startup")
async def startup_event():
    asyncio.create_task(idle_monitor_task())

@app.get("/", response_class=HTMLResponse)
async def read_root(request: Request):
    return templates.TemplateResponse("index.html", {"request": request, "auto_shutdown_enabled": auto_shutdown_enabled})

@app.post("/api/wake")
async def wake_endpoint():
    global last_activity_timestamp
    mac_address = config["workstation"]["mac_address"]
    response = await send_wol_packet(mac_address)
    last_activity_timestamp = datetime.datetime.now()
    return response

@app.post("/api/shutdown")
async def shutdown_endpoint():
    host = config["workstation"]["host"]
    port = config["workstation"]["port"]
    user = config["workstation"]["user"]
    key_path = config["workstation"]["ssh_key_path"]
    response = await shutdown_workstation(host, port, user, key_path)
    return response

@app.get("/api/status")
async def status_endpoint():
    host = config["workstation"]["host"]
    port = config["workstation"]["port"]
    user = config["workstation"]["user"]
    key_path = config["workstation"]["ssh_key_path"]
    
    status_info = await get_workstation_status(host, port, user, key_path)
    
    # Add last activity timestamp to the status
    status_info["last_activity"] = last_activity_timestamp.strftime("%Y-%m-%d %H:%M:%S")
    status_info["auto_shutdown_enabled"] = auto_shutdown_enabled
    return status_info

@app.post("/api/heartbeat")
async def heartbeat_endpoint():
    global last_activity_timestamp
    last_activity_timestamp = datetime.datetime.now()
    return {"message": "Heartbeat received, idle timer reset."}

@app.get("/api/config")
async def get_app_config():
    return {"app_config": {"auto_shutdown_enabled": auto_shutdown_enabled}}

@app.put("/api/config")
async def update_app_config(new_config: dict):
    global auto_shutdown_enabled
    if "auto_shutdown_enabled" in new_config:
        auto_shutdown_enabled = new_config["auto_shutdown_enabled"]
        return {"message": "Configuration updated", "auto_shutdown_enabled": auto_shutdown_enabled}
    return {"message": "No valid configuration provided"}, 400

async def idle_monitor_task():
    global last_activity_timestamp
    global auto_shutdown_enabled

    idle_timeout_minutes = config["app"]["idle_timeout_minutes"]
    check_interval_seconds = config["app"]["check_interval_seconds"]

    while True:
        await asyncio.sleep(check_interval_seconds)
        
        host = config["workstation"]["host"]
        port = config["workstation"]["port"]
        user = config["workstation"]["user"]
        key_path = config["workstation"]["ssh_key_path"]

        status_info = await get_workstation_status(host, port, user, key_path)

        if status_info["status"] == "Online" and auto_shutdown_enabled:
            current_idle_time = (datetime.datetime.now() - last_activity_timestamp).total_seconds() / 60
            print(f"Workstation online, auto-shutdown enabled. Idle time: {current_idle_time:.2f} minutes")
            if current_idle_time >= idle_timeout_minutes:
                print(f"Idle threshold reached ({idle_timeout_minutes} minutes). Initiating shutdown.")
                await shutdown_workstation(host, port, user, key_path)
                # Optionally, disable auto-shutdown after initiating a shutdown to prevent immediate re-shutdown
                auto_shutdown_enabled = False
        else:
            print(f"Workstation status: {status_info['status']}, auto-shutdown enabled: {auto_shutdown_enabled}. Not checking idle.")


