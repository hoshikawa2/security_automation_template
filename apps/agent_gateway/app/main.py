import os
from typing import Any

import httpx
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

BACKEND_URL = os.getenv("SECURITY_AGENT_URL", "http://localhost:8000")
app = FastAPI(title="Security Agent Gateway")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_credentials=False, allow_methods=["*"], allow_headers=["*"])

class GatewayRequest(BaseModel):
    channel: str = "web"
    tenant_id: str = "default"
    session_id: str | None = None
    payload: dict[str, Any] = Field(default_factory=dict)

class ApprovalRequest(BaseModel):
    session_id: str
    approved_by: str = "demo-operator"

@app.get("/health")
async def health():
    return {"status": "ok", "service": "agent_gateway", "backend": BACKEND_URL}

@app.get("/ready")
async def ready():
    try:
        async with httpx.AsyncClient(timeout=3, trust_env=False) as client:
            response = await client.get(f"{BACKEND_URL}/ready")
            response.raise_for_status()
        return {"status": "ready", "backend": BACKEND_URL}
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"security agent unavailable: {exc}") from exc

@app.post("/gateway/message")
async def gateway_message(request: GatewayRequest):
    payload = dict(request.payload)
    payload.setdefault("session_id", request.session_id or "global-security-demo")
    payload.setdefault("tenant_id", request.tenant_id)
    envelope = {"channel": request.channel, "tenant_id": request.tenant_id, "payload": payload}
    try:
        async with httpx.AsyncClient(timeout=180, trust_env=False) as client:
            response = await client.post(f"{BACKEND_URL}/gateway/message", json=envelope)
            response.raise_for_status()
            result = response.json()
    except httpx.HTTPStatusError as exc:
        raise HTTPException(status_code=502, detail={"backend_status": exc.response.status_code, "body": exc.response.text}) from exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"backend call failed: {exc}") from exc
    metadata = dict(result.get("metadata") or {})
    metadata.update({"gateway": "security-agent-gateway", "selected_backend": "security_agent"})
    result["metadata"] = metadata
    return result

@app.post("/gateway/approve")
async def gateway_approve(request: ApprovalRequest):
    try:
        async with httpx.AsyncClient(timeout=180, trust_env=False) as client:
            response = await client.post(f"{BACKEND_URL}/gateway/approve", json=request.model_dump())
            response.raise_for_status()
            result = response.json()
    except httpx.HTTPStatusError as exc:
        raise HTTPException(status_code=502, detail={"backend_status": exc.response.status_code, "body": exc.response.text}) from exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"backend approval failed: {exc}") from exc
    metadata = dict(result.get("metadata") or {})
    metadata.update({"gateway": "security-agent-gateway", "selected_backend": "security_agent"})
    result["metadata"] = metadata
    return result
