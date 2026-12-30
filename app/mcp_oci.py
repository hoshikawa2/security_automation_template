"""OCI MCP adapter with guarded evidence and mutation operations.

Read operations use the OCI SDK directly. Mutations are disabled by default
and require ``OCI_MUTATIONS_ENABLED=true`` plus the specific identifiers and
permissions described in the README. Endpoint containment is delegated to an
explicit executor because OCI does not provide one universal endpoint-isolate
API for every endpoint product.
"""
import os
from datetime import datetime, timezone
from typing import Any



class OCIRealMCP:
    def __init__(self) -> None:
        self.config_file = os.getenv("OCI_CONFIG_FILE", "~/.oci/config")
        self.profile = os.getenv("OCI_PROFILE", "DEFAULT")
        self.compartment_id = os.getenv("OCI_COMPARTMENT_ID") or os.getenv("OCI_TENANCY_ID")
        self.region = os.getenv("OCI_REGION")
        self.mutations_enabled = os.getenv("OCI_MUTATIONS_ENABLED", "false").lower() == "true"
        self.containment_executor_url = os.getenv("OCI_CONTAINMENT_EXECUTOR_URL")
        self.executor_token = os.getenv("OCI_EXECUTOR_TOKEN")

    def _config(self) -> Any:
        import oci
        config = oci.config.from_file(os.path.expanduser(self.config_file), self.profile)
        if self.region:
            config["region"] = self.region
        return config

    def _cloud_guard_problems(self) -> dict[str, Any]:
        import oci
        if not self.compartment_id:
            return {"status": "CONFIGURATION_REQUIRED", "detail": "Defina OCI_COMPARTMENT_ID ou OCI_TENANCY_ID."}
        client = oci.cloud_guard.CloudGuardClient(self._config())
        response = client.list_problems(compartment_id=self.compartment_id, limit=20)
        items = []
        for item in response.data.items or []:
            items.append({"id": getattr(item, "id", None), "lifecycle_state": getattr(item, "lifecycle_state", None), "risk_level": getattr(item, "risk_level", None), "title": getattr(item, "problem_name", None) or getattr(item, "display_name", None)})
        return {"status": "OCI_READ_ONLY", "service": "cloud_guard", "count": len(items), "problems": items}

    def _identity_users(self) -> dict[str, Any]:
        import oci
        if not self.compartment_id:
            return {"status": "CONFIGURATION_REQUIRED", "detail": "Defina OCI_COMPARTMENT_ID ou OCI_TENANCY_ID."}
        client = oci.identity.IdentityClient(self._config())
        response = client.list_users(compartment_id=self.compartment_id, limit=20)
        users = [{"id": getattr(item, "id", None), "name": getattr(item, "name", None), "lifecycle_state": getattr(item, "lifecycle_state", None)} for item in response.data]
        return {"status": "OCI_READ_ONLY", "service": "identity", "count": len(users), "users": users}

    def invoke(self, tool: str, arguments: dict[str, Any]) -> dict[str, Any]:
        timestamp = datetime.now(timezone.utc).isoformat()
        if tool.startswith("prepare_"):
            return {"timestamp": timestamp, "mcp_server": "oci", "tool": tool, "mode": "OCI_READ_ONLY_SAFE_MODE", "status": "BLOCKED_APPROVAL", "result": "Ação disruptiva não foi enviada à OCI; aprovação e um executor separado seriam necessários.", "log": f"[OCI-BLOCKED] tool={tool} | nenhuma mutação foi executada"}
        try:
            if tool == "inspect_identity":
                result = self._identity_users()
            elif tool in {"lookup_threat_intel", "inspect_endpoint", "inspect_network"}:
                result = self._cloud_guard_problems()
            else:
                result = self._cloud_guard_problems()
            return {"timestamp": timestamp, "mcp_server": "oci", "tool": tool, "mode": "OCI_READ_ONLY", "status": result.get("status", "OCI_READ_ONLY"), "result": result, "log": f"[OCI] tool={tool} | chamada real somente leitura concluída"}
        except Exception as exc:
            return {"timestamp": timestamp, "mcp_server": "oci", "tool": tool, "mode": "OCI_READ_ONLY", "status": "OCI_ERROR", "error": str(exc), "log": f"[OCI-ERROR] tool={tool} | {exc}"}

    def approve(self, operation: str, arguments: dict[str, Any]) -> dict[str, Any]:
        timestamp = datetime.now(timezone.utc).isoformat()
        if not self.mutations_enabled:
            return {"timestamp": timestamp, "mcp_server": "oci", "tool": operation, "mode": "OCI_MUTATION_GUARDED", "status": "OCI_MUTATION_BLOCKED", "result": "Mutações OCI estão desabilitadas. Defina OCI_MUTATIONS_ENABLED=true somente após configurar IAM, aprovação e testes.", "log": f"[OCI-BLOCKED] operation={operation} | OCI_MUTATIONS_ENABLED=false"}
        try:
            if operation == "prepare_credential_revocation":
                return self._revoke_identity_user(arguments, timestamp)
            if operation == "prepare_containment":
                return self._contain_endpoint(arguments, timestamp)
            return {"timestamp": timestamp, "mcp_server": "oci", "tool": operation, "mode": "OCI_MUTATION_GUARDED", "status": "UNSUPPORTED_OPERATION", "result": "Operação sem executor OCI configurado.", "log": f"[OCI-UNSUPPORTED] operation={operation}"}
        except Exception as exc:
            return {"timestamp": timestamp, "mcp_server": "oci", "tool": operation, "mode": "OCI_MUTATION_GUARDED", "status": "OCI_MUTATION_ERROR", "error": str(exc), "log": f"[OCI-MUTATION-ERROR] operation={operation} | {exc}"}

    def _revoke_identity_user(self, arguments: dict[str, Any], timestamp: str) -> dict[str, Any]:
        """Disable an OCI IAM user; this is a template operation, not API-key deletion."""
        import oci
        user_id = arguments.get("identity_user_id")
        if not user_id:
            return {"timestamp": timestamp, "mcp_server": "oci", "tool": "revoke_identity_user", "mode": "OCI_MUTATION_GUARDED", "status": "IDENTITY_USER_ID_REQUIRED", "result": "Informe identity_user_id (OCID do usuário); nome textual não é suficiente para uma mutação segura.", "log": "[OCI-BLOCKED] identity_user_id ausente"}
        client = oci.identity.IdentityClient(self._config())
        details = oci.identity.models.UpdateUserDetails(lifecycle_state="INACTIVE")
        response = client.update_user(user_id=user_id, update_user_details=details)
        return {"timestamp": timestamp, "mcp_server": "oci", "tool": "revoke_identity_user", "mode": "OCI_MUTATION", "status": "OCI_MUTATION_COMPLETED", "result": {"user_id": user_id, "lifecycle_state": getattr(response.data, "lifecycle_state", "INACTIVE")}, "log": f"[OCI] usuário IAM desabilitado user_id={user_id}"}

    def _contain_endpoint(self, arguments: dict[str, Any], timestamp: str) -> dict[str, Any]:
        """Delegate endpoint isolation to the product-specific executor."""
        endpoint_id = arguments.get("endpoint_id")
        if not endpoint_id:
            return {"timestamp": timestamp, "mcp_server": "oci", "tool": "contain_endpoint", "mode": "OCI_MUTATION_GUARDED", "status": "ENDPOINT_ID_REQUIRED", "result": "Informe endpoint_id para contenção.", "log": "[OCI-BLOCKED] endpoint_id ausente"}
        if not self.containment_executor_url:
            return {"timestamp": timestamp, "mcp_server": "oci", "tool": "contain_endpoint", "mode": "OCI_MUTATION_GUARDED", "status": "CONTAINMENT_EXECUTOR_REQUIRED", "result": "Configure OCI_CONTAINMENT_EXECUTOR_URL para o produto de endpoint escolhido.", "log": "[OCI-BLOCKED] executor de endpoint não configurado"}
        headers = {"Authorization": f"Bearer {self.executor_token}"} if self.executor_token else {}
        import httpx
        with httpx.Client(timeout=30, trust_env=False) as client:
            response = client.post(self.containment_executor_url, json={"endpoint_id": endpoint_id, "action": "isolate", "reason": arguments.get("text", "")}, headers=headers)
            response.raise_for_status()
        return {"timestamp": timestamp, "mcp_server": "oci", "tool": "contain_endpoint", "mode": "OCI_MUTATION", "status": "OCI_MUTATION_COMPLETED", "result": response.json(), "log": f"[OCI] contenção delegada endpoint_id={endpoint_id}"}
