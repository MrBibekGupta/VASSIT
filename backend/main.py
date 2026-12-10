
"""
VA Assist (VAssist) - Main FastAPI Backend Server
=================================================
This file is the central entry point for the VAssist Python API.
It sets up:
1. FastAPI application and CORS middleware for the React frontend.
2. MongoDB connection for storing and retrieving conversation history.
3. Background VoiceService for hands-free wake-word ("Hey Maya") and speech recognition.
4. WebSocket bridges for real-time UI updates (/api/ws) and Chrome extension control (/api/extension/ws).
5. REST API endpoints for health checks, conversations, voice control, and command execution.
"""

import json
import os
import time
import asyncio
from typing import List, Dict, Any, Optional
from contextlib import asynccontextmanager

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from pymongo import MongoClient
from pymongo.errors import PyMongoError
from pydantic import BaseModel

from pathlib import Path
from .conversation import (
    ConversationCreate,
    create_conversation_document,
)
from .conversation_manager import CONVERSATION_MANAGER
from .terminal_logger import TERMINAL_LOGGER
from . import dispatcher
from .voice_service import voice_service


# Load .env: prioritize backend/.env, then project root .env
_backend_env = Path(__file__).resolve().parent / ".env"
_root_env = Path(__file__).resolve().parent.parent / ".env"
if _backend_env.exists():
    load_dotenv(_backend_env, override=True)
if _root_env.exists():
    load_dotenv(_root_env, override=False)
load_dotenv()

MONGODB_URI = os.getenv("MONGODB_URI", "mongodb://localhost:27017")
MONGODB_DB = os.getenv("MONGODB_DB", "va_assist")

client = None
database = None
conversations_collection = None


def init_mongo():
    global client, database, conversations_collection

    if not MONGODB_URI:
        return None

    try:
        client = MongoClient(
            MONGODB_URI,
            serverSelectionTimeoutMS=2000
        )
        database = client[MONGODB_DB]
        conversations_collection = database["conversations"]
        CONVERSATION_MANAGER.set_collection(conversations_collection)
        TERMINAL_LOGGER.mongodb(f"Connected to MongoDB database '{MONGODB_DB}' (collection: conversations).")

        return client

    except Exception as err:
        TERMINAL_LOGGER.error(f"MongoDB connection initialization warning: {err}")
        return None


class ConnectionManager:
    """Manages active WebSocket connections to React frontend clients."""

    def __init__(self):
        self.active_connections: List[WebSocket] = []
        self.loop: Optional[asyncio.AbstractEventLoop] = None

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)

    def disconnect(self, websocket: WebSocket):
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)

    async def broadcast_json(self, message: Dict[str, Any]):
        for connection in list(self.active_connections):
            try:
                await connection.send_json(message)
            except Exception:
                self.disconnect(connection)

    def broadcast_sync(self, message: Dict[str, Any]):
        """Safe thread-safe broadcast callable from background worker threads."""
        if self.loop and self.loop.is_running():
            asyncio.run_coroutine_threadsafe(
                self.broadcast_json(message),
                self.loop
            )


manager = ConnectionManager()


def _save_to_mongodb_direct(
    user_cmd: str,
    assistant_resp: str,
    lang: str = "en"
):
    """Persist conversation directly to MongoDB from the dispatcher."""

    global conversations_collection

    if conversations_collection is None:
        init_mongo()

    try:
        # Save assistant response to the active conversation
        CONVERSATION_MANAGER.record_assistant_response(assistant_resp, lang)
    except Exception as err:
        TERMINAL_LOGGER.error(f"Failed to save to MongoDB directly: {err}")


def is_port_in_use(port: int = 8000, host: str = "127.0.0.1") -> bool:
    """Check if the specified host and port has an active TCP listener."""
    import socket
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(1.0)
        return s.connect_ex((host, port)) == 0


def is_va_assist_backend_healthy(port: int = 8000, host: str = "127.0.0.1") -> bool:
    """Check if the process listening on host:port responds as a healthy VA Assist backend."""
    import urllib.request
    try:
        req = urllib.request.Request(
            f"http://{host}:{port}/api/health",
            headers={"User-Agent": "VA-Assist-Startup-Check"}
        )
        with urllib.request.urlopen(req, timeout=2.5) as resp:
            if resp.status == 200:
                data = json.loads(resp.read().decode("utf-8"))
                if data.get("service") == "VA Assist Python API" or data.get("success") is True:
                    return True
    except Exception:
        try:
            req_root = urllib.request.Request(
                f"http://{host}:{port}/",
                headers={"User-Agent": "VA-Assist-Startup-Check"}
            )
            with urllib.request.urlopen(req_root, timeout=2.0) as resp_root:
                if resp_root.status == 200:
                    data_root = json.loads(resp_root.read().decode("utf-8"))
                    if "VA Assist" in data_root.get("message", ""):
                        return True
        except Exception:
            pass
    return False


_SERVER_START_TIME = time.time()

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Duplicate instance detection: If another healthy VA Assist backend already owns port 8000,
    # suppress duplicate MongoDB connections, VoiceService worker threads, and bridge binding.
    # Ignore our own parent process (e.g. Uvicorn reloader owning the shared listening socket).
    is_duplicate = False
    try:
        import psutil
        my_pid = os.getpid()
        parent_pid = psutil.Process(my_pid).ppid()
        for conn in psutil.net_connections(kind="tcp"):
            if conn.status == "LISTEN" and conn.laddr.port == 8000 and conn.pid not in {my_pid, parent_pid}:
                if is_va_assist_backend_healthy(8000):
                    is_duplicate = True
                    break
    except Exception:
        pass

    if is_duplicate:
        print("[FASTAPI LIFESPAN] Notice: An active VA Assist backend is already running on http://127.0.0.1:8000.")
        print("[FASTAPI LIFESPAN] Suppressing duplicate MongoDB, VoiceService, and Chrome bridge initialization.")
        yield
        return

    manager.loop = asyncio.get_running_loop()

    from . import extension_bridge
    extension_bridge.BRIDGE.set_loop(manager.loop)

    if os.getenv("VA_ASSIST_TESTING", "").strip() == "1":
        dispatcher.set_broadcast_callback(manager.broadcast_sync)
        yield
        return

    dispatcher.set_broadcast_callback(manager.broadcast_sync)
    dispatcher.set_db_saver(_save_to_mongodb_direct)
    CONVERSATION_MANAGER.set_broadcast_callback(
        lambda event_type, payload: manager.broadcast_sync({"type": event_type, **payload})
    )

    try:
        if client is None:
            init_mongo()

        if client:
            client.admin.command("ping")
            print("MongoDB connected successfully!")

    except Exception as error:
        print(f"MongoDB connection notice: {error}")

    # Check Chrome extension bridge status (Communicates with existing Chrome without launching any browser)
    try:
        from . import extension_bridge
        if extension_bridge.BRIDGE.is_connected():
            print("[BROWSER] Connected to existing Chrome via Chrome Extension Bridge.")
        else:
            print("[BROWSER] Existing Chrome extension is not yet connected. Awaiting extension at ws://127.0.0.1:8000/api/extension/ws.")
    except Exception as error:
        print(f"[BROWSER] Startup extension bridge notice: {error}")

    # Launch background voice listener (Hey Maya ONNX wake-word model & mic engine)
    voice_service.start(broadcast_fn=manager.broadcast_sync)

    yield

    print("[FASTAPI LIFESPAN] Graceful shutdown in progress...")
    voice_service.stop()

    if client:
        try:
            client.close()
        except Exception:
            pass


app = FastAPI(
    title="VA Assist API",
    description="Python backend for the VA Assist voice assistant",
    version="1.0.0",
    lifespan=lifespan,
)


app.add_middleware(
    CORSMiddleware,
    allow_origin_regex=r"^(https?://(localhost|127\.0\.0\.1)(:\d+)?|chrome-extension://.*)$",
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:5174",
        "http://127.0.0.1:5174",
        "http://localhost:5175",
        "http://127.0.0.1:5175",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def serialize_conversation(document: dict) -> dict:
    return CONVERSATION_MANAGER.serialize_conversation(document)


@app.get("/")
def home():
    return {
        "success": True,
        "message": "VA Assist Python backend is running!",
    }


class SwitchServiceRequest(BaseModel):
    service_id: str
    reason: Optional[str] = "Manual switch via API"


@app.get("/api/service/active")
def get_active_service():
    from .service_manager import SERVICE_MANAGER
    return {
        "success": True,
        **SERVICE_MANAGER.get_active_service()
    }


@app.post("/api/service/switch")
def switch_service_endpoint(req: SwitchServiceRequest):
    from .service_manager import SERVICE_MANAGER
    ok = SERVICE_MANAGER.switch_service(req.service_id, reason=req.reason or "API switch request")
    if not ok:
        raise HTTPException(status_code=400, detail=f"Invalid service identifier: {req.service_id}")
    return {
        "success": True,
        **SERVICE_MANAGER.get_active_service()
    }


@app.get("/api/service/list")
def list_services_endpoint():
    from .service_manager import SERVICE_MANAGER
    return {
        "success": True,
        "services": SERVICE_MANAGER.get_all_services(),
        "active_service": SERVICE_MANAGER.get_active_service(),
    }


@app.get("/api/health")
def health():
    global client
    database_status = "disconnected"

    try:
        if client is None:
            init_mongo()
        if client is not None:
            client.admin.command("ping")
            database_status = "connected"
    except Exception:
        database_status = "disconnected"

    return {
        "success": True,
        "status": (
            "healthy"
            if database_status == "connected"
            else "degraded"
        ),
        "service": "VA Assist Python API",
        "database": database_status,
    }


@app.post("/api/conversations", status_code=201)
def save_conversation(conversation: ConversationCreate):

    if not conversation.userCommand.strip():
        raise HTTPException(
            status_code=400,
            detail="User command cannot be empty.",
        )

    if not conversation.assistantResponse.strip():
        raise HTTPException(
            status_code=400,
            detail="Assistant response cannot be empty.",
        )

    if conversations_collection is None:
        init_mongo()

    if conversations_collection is None:
        raise HTTPException(
            status_code=503,
            detail="Database connection is currently unavailable.",
        )

    try:
        document = create_conversation_document(conversation)

        # Prevent duplicate records
        existing = conversations_collection.find_one({
            "userCommand": document["userCommand"],
            "assistantResponse": document["assistantResponse"],
            "language": document["language"],
        })

        if existing:
            # Return the existing document
            saved = existing

        else:
            result = conversations_collection.insert_one(document)

            saved = conversations_collection.find_one({
                "_id": result.inserted_id
            })

        if saved is None:
            raise HTTPException(
                status_code=500,
                detail="Conversation was saved but could not be retrieved.",
            )

        return {
            "success": True,
            "message": "Conversation saved successfully!",
            "data": serialize_conversation(saved),
        }

    except PyMongoError as error:
        print(f"Save conversation error: {error}")

        raise HTTPException(
            status_code=500,
            detail="Could not save conversation.",
        ) from error


@app.get("/api/conversations")
def get_conversations(skip: int = 0, limit: int = 100):

    if skip < 0:
        raise HTTPException(
            status_code=400,
            detail="Skip cannot be negative.",
        )

    if limit < 1 or limit > 500:
        raise HTTPException(
            status_code=400,
            detail="Limit must be between 1 and 500.",
        )

    if conversations_collection is None:
        init_mongo()

    if conversations_collection is None:
        return {
            "success": True,
            "count": 0,
            "total": 0,
            "data": [],
            "notice": "Database is running in offline/degraded mode.",
        }

    try:
        # Fetch paginated conversations, newest first
        documents = CONVERSATION_MANAGER.list_conversations(skip=skip, limit=limit)
        total = conversations_collection.count_documents({})

        return {
            "success": True,
            "count": len(documents),
            "total": total,
            "data": documents,
        }

    except PyMongoError as error:
        print(f"Fetch conversations error: {error}")

        return {
            "success": True,
            "count": 0,
            "total": 0,
            "data": [],
            "notice": "Database is temporarily unreachable.",
        }


@app.post("/api/conversations/new")
def start_new_conversation_endpoint():
    """Explicitly reset active conversation so the next interaction starts a new conversation."""
    return CONVERSATION_MANAGER.start_new_conversation()


@app.post("/api/conversations/{conversation_id}/select")
def select_conversation_endpoint(conversation_id: str):
    """Set active conversation and retrieve its full message history."""
    conv = CONVERSATION_MANAGER.select_conversation(conversation_id)
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    return {"success": True, "data": conv}


@app.get("/api/conversations/{conversation_id}")
def get_conversation_by_id_endpoint(conversation_id: str):
    """Fetch complete conversation and message stream in chronological order."""
    conv = CONVERSATION_MANAGER.get_conversation_by_id(conversation_id)
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    return {"success": True, "data": conv}


class CommandRequest(BaseModel):
    command: str


@app.post("/api/command")
def process_command_endpoint(payload: CommandRequest):
    """
    Execute a text or typed voice command using the universal dispatcher.

    Args:
        payload (CommandRequest): JSON body containing the user's command string.

    Returns:
        dict: Execution status, assistant response text, optional search results,
              and the active conversation ID/title.
    """

    # Remove leading/trailing whitespace and reject empty commands
    cmd = payload.command.strip()

    if not cmd:
        raise HTTPException(
            status_code=400,
            detail="Command cannot be empty."
        )

    handled, response = dispatcher.execute_command(cmd)

    search_results = []
    try:
        if hasattr(dispatcher, "get_latest_search_results"):
            search_results = dispatcher.get_latest_search_results()
        if not search_results:
            from .browser_modules.search_engine import search_engine
            session = search_engine.get_latest_search_session()
            if session.get("results") and (time.time() - session.get("timestamp", 0) < 600.0):
                search_results = session.get("results", [])
    except Exception:
        pass

    return {
        "success": True,
        "handled": handled,
        "command": cmd,
        "response": response,
        "searchResults": search_results,
        "conversationId": CONVERSATION_MANAGER.active_conversation_id,
        "conversationTitle": getattr(CONVERSATION_MANAGER, "_active_title", ""),
    }


@app.get("/api/voice/status")
def get_voice_status():
    """Retrieve current voice engine state."""
    return voice_service.get_status()


@app.post("/api/voice/pause")
def pause_voice():
    """Pause wake-word detection and microphone listening."""
    voice_service.pause()
    return voice_service.get_status()


@app.post("/api/voice/resume")
def resume_voice():
    """Resume wake-word detection."""
    voice_service.resume()
    return voice_service.get_status()


@app.post("/api/voice/restart")
def restart_voice():
    """Restart the voice engine pipeline."""
    voice_service.restart()
    return voice_service.get_status()


@app.post("/api/voice/stop")
def stop_voice():
    """Stop the voice engine."""
    voice_service.stop()
    return voice_service.get_status()


@app.websocket("/api/extension/ws")
@app.websocket("/api/extension/ws/")
async def extension_websocket_endpoint(websocket: WebSocket):
    """Direct WebSocket bridge for the VA Assist Chrome Extension running in existing Chrome."""
    from . import extension_bridge
    await extension_bridge.BRIDGE.handle_websocket(websocket)


@app.get("/api/extension/status")
def get_extension_status():
    """Check connection status of the existing Chrome extension."""
    from . import extension_bridge
    return extension_bridge.BRIDGE.get_status()


@app.post("/api/extension/reload")
def reload_extension_endpoint():
    """Trigger reload of the extension in existing Chrome without browser restart."""
    from . import extension_bridge
    ok, msg = extension_bridge.BRIDGE.reload_extension()
    return {"success": ok, "message": msg}


class HeartbeatPayload(BaseModel):
    sessionId: Optional[str] = ""
    info: Optional[Dict[str, Any]] = None


@app.post("/api/extension/heartbeat")
def extension_heartbeat(payload: HeartbeatPayload):
    """Receive HTTP heartbeat from the Chrome extension."""
    from . import extension_bridge
    extension_bridge.BRIDGE.record_heartbeat(
        session_id=payload.sessionId or "",
        info=payload.info
    )
    return {
        "success": True,
        "status": extension_bridge.BRIDGE.get_status()
    }


@app.post("/api/extension/test_action")
def test_extension_action(payload: Dict[str, Any]):
    """Send arbitrary command to extension bridge for test verification."""
    from . import extension_bridge
    action = payload.get("action", "video_action")
    params = dict(payload.get("params") or {})
    if action == "social_action" and "payload" not in params:
        extra = {k: v for k, v in params.items() if k not in {"platform", "action"}}
        if extra:
            params = {
                "platform": params.get("platform", ""),
                "action": params.get("action", ""),
                "payload": extra,
            }
    return extension_bridge.BRIDGE.send_command_sync(action, params)


@app.get("/api/diagnostic")
def get_system_diagnostic():
    """Complete diagnostic endpoint for VA Assist system health and existing Chrome status."""
    global client
    from . import extension_bridge

    db_status = "disconnected"
    try:
        if client is None:
            init_mongo()
        if client:
            client.admin.command("ping")
            db_status = "connected"
    except Exception:
        db_status = "disconnected"

    # Detect existing Chrome processes without spawning anything
    chrome_procs = []
    try:
        import psutil
        for p in psutil.process_iter(["pid", "name"]):
            if (p.info.get("name") or "").lower() == "chrome.exe":
                chrome_procs.append(p.info.get("pid"))
    except Exception:
        pass

    ext_status = extension_bridge.BRIDGE.get_status()
    v_status = voice_service.get_status()

    # Query active tab if extension is connected
    active_tab = None
    if ext_status.get("connected"):
        try:
            active_tab = extension_bridge.BRIDGE.get_current_url()
        except Exception:
            pass

    # Granular failure diagnosis
    diagnosis_reason = ext_status.get("state_category", "unknown")
    if not len(chrome_procs):
        diagnosis_reason = "chrome_not_running"
    elif not ext_status.get("connected"):
        if ext_status.get("registration") == "pending":
            diagnosis_reason = "registration_failed"
        elif ext_status.get("seconds_since_heartbeat") and ext_status.get("seconds_since_heartbeat") > 25.0:
            diagnosis_reason = "heartbeat_expired"
        elif ext_status.get("last_disconnect_reason"):
            diagnosis_reason = "websocket_connection_failed"
        else:
            diagnosis_reason = "extension_not_installed"
    else:
        diagnosis_reason = "extension_connected_and_ready"

    return {
        "success": True,
        "timestamp": time.time(),
        "backend": {
            "status": "running",
            "uptime_seconds": round(time.time() - _SERVER_START_TIME, 1),
            "websocket_route": "/api/extension/ws",
            "websocket_registered": True
        },
        "database": {
            "status": db_status,
            "connected": db_status == "connected"
        },
        "voice_engine": {
            "running": v_status.get("running", False),
            "paused": v_status.get("paused", False),
            "state": v_status.get("state", "unknown"),
            "last_command": v_status.get("last_command", ""),
            "last_response": v_status.get("last_response", ""),
        },
        "extension_bridge": {
            "connected": ext_status.get("connected", False),
            "state_category": ext_status.get("state_category", ""),
            "diagnosis": diagnosis_reason,
            "status_text": ext_status.get("status_text", ""),
            "registration": ext_status.get("registration", "none"),
            "session_id": ext_status.get("session_id", ""),
            "connected_at": ext_status.get("connected_at", 0.0),
            "connection_duration_seconds": ext_status.get("connection_duration_seconds", 0.0),
            "last_heartbeat": ext_status.get("last_heartbeat", 0.0),
            "seconds_since_heartbeat": ext_status.get("seconds_since_heartbeat"),
            "total_commands_executed": ext_status.get("total_commands_executed", 0),
            "last_disconnect_reason": ext_status.get("last_disconnect_reason", ""),
            "last_disconnect_time": ext_status.get("last_disconnect_time", 0.0),
            "last_connection_error": ext_status.get("last_connection_error", ""),
            "active_browser_tab": active_tab
        },
        "existing_chrome": {
            "running": len(chrome_procs) > 0,
            "process_count": len(chrome_procs),
            "pids": chrome_procs[:5],
            "controlled_via": "Chrome Extension Bridge" if ext_status.get("connected") else "Waiting for extension connection"
        }
    }


@app.websocket("/api/ws")
async def websocket_endpoint(websocket: WebSocket):
    """Real-time event stream for frontend dashboard."""

    await manager.connect(websocket)

    # Send initial status reflecting active voice engine state
    v_status = voice_service.get_status()
    current_state = v_status.get("state", "waiting")
    await websocket.send_json({
        "type": "connected",
        "status": current_state,
        "wake_word": "waiting" if current_state in ("waiting", "idle") else False,
        "message": "Connected to VA Assist real-time event stream.",
        "voice_engine": v_status,
    })

    try:
        from .service_manager import SERVICE_MANAGER
        await websocket.send_json({
            "type": "active_service",
            **SERVICE_MANAGER.get_active_service()
        })
    except Exception:
        pass

    try:
        while True:
            data = await websocket.receive_text()

            try:
                msg_json = json.loads(data)
                m_type = msg_json.get("type")

                if m_type == "command":
                    c_text = msg_json.get("command", "")
                    if c_text:
                        dispatcher.execute_command(c_text)

                elif m_type == "pause":
                    voice_service.pause()

                elif m_type == "resume":
                    voice_service.resume()

                elif m_type == "restart":
                    voice_service.restart()

                elif m_type == "stop":
                    voice_service.stop()

            except Exception:
                pass

    except WebSocketDisconnect:
        manager.disconnect(websocket)


def run_server(host: str = "127.0.0.1", port: int = 8000, reload: bool = True):
    """Supported startup entry point with preflight duplicate detection."""
    import sys

    if is_port_in_use(port, host):
        if is_va_assist_backend_healthy(port, host):
            print(f"[VA Assist] Backend API Server is already running and healthy at http://{host}:{port}.")
            print("[VA Assist] Reusing existing backend instance. Clean exit — no duplicate process launched.")
            sys.exit(0)
        else:
            print(
                f"[-] CONFLICT: Port {port} is already in use by another application that is not VA Assist.",
                file=sys.stderr,
            )
            print(
                "    Aborting backend startup to prevent duplicate launch and socket collision ([Errno 10048]).",
                file=sys.stderr,
            )
            sys.exit(1)

    import uvicorn
    uvicorn.run("backend.main:app", host=host, port=port, reload=reload, reload_dirs=["backend"] if reload else None)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Start VA Assist Backend API Server")
    parser.add_argument("--host", default="127.0.0.1", help="Host interface to bind")
    parser.add_argument("--port", type=int, default=8000, help="Port to bind")
    parser.add_argument("--reload", action="store_true", help="Enable auto-reload (development only)")
    parser.add_argument("--no-reload", action="store_true", help="Disable auto-reload (default)")
    args = parser.parse_args()
    use_reload = bool(args.reload and not args.no_reload)
    run_server(host=args.host, port=args.port, reload=use_reload)


