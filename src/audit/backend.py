"""Backend truth/snapshot/tenant helper for the Immich semantic audit.

Direct REST calls are used ONLY for independent truth checks, pre/post
snapshots, disposable tenant setup/teardown and residue scans. Never for
replacing an MCP call whose behavior is under test.
"""

from __future__ import annotations

import os
import secrets
from typing import Any

import httpx

from .mcp_client import AuditError


def _extract_objects(data: Any) -> list[dict[str, Any]]:
    if isinstance(data, list):
        return [x for x in data if isinstance(x, dict)]
    if isinstance(data, dict):
        for key in (
            "items", "assets", "albums", "tags", "people", "libraries",
            "memories", "stacks", "sharedLinks", "shared_links", "users",
            "partners", "duplicates", "results",
        ):
            value = data.get(key)
            if isinstance(value, list):
                return [x for x in value if isinstance(x, dict)]
            if isinstance(value, dict):
                for inner in ("items", "assets"):
                    if isinstance(value.get(inner), list):
                        return [x for x in value[inner] if isinstance(x, dict)]
    return []


class ImmichAdapter:
    def __init__(self, api_key: str, base_url: str | None = None):
        self.api_key = api_key or ""
        self.base_url = (
            base_url
            or os.getenv("IMMICH_BASE_URL")
            or ""
        ).rstrip("/")
        if not self.base_url:
            raise AuditError("IMMICH_BASE_URL is required for snapshot/residue checks")
        self.client = httpx.Client(
            timeout=180.0,
            headers={"x-api-key": self.api_key, "Content-Type": "application/json"},
        )
        self.profile: dict[str, Any] = {}
        self.own_user_id = ""
        self.snapshot_before: dict[str, dict[str, Any]] = {}
        self.tenant: dict[str, Any] | None = None
        self.tenant_api_key = ""
        self.allowed_mutation_ids: set[str] = set()
        self._asset_search_works = True

    # -- low level ---------------------------------------------------------

    def _request(self, method: str, path: str, **kwargs: Any) -> Any:
        response = self.client.request(method, f"{self.base_url}/api{path}", **kwargs)
        if response.status_code == 204:
            return {}
        if response.status_code >= 400:
            raise AuditError(
                f"backend {method} {path} failed: {response.status_code} {response.text[:400]}"
            )
        if not response.content:
            return {}
        return response.json()

    def _get(self, path: str, params: dict[str, Any] | None = None) -> Any:
        return self._request("GET", path, params=params)

    def _post(self, path: str, payload: dict[str, Any] | None = None) -> Any:
        return self._request("POST", path, json=payload or {})

    def _delete(self, path: str, payload: dict[str, Any] | None = None) -> Any:
        return self._request("DELETE", path, json=payload or {})

    # -- resource discovery ------------------------------------------------

    def _resource_objects(self, resource: str) -> list[dict[str, Any]]:
        if resource == "assets":
            if not self._asset_search_works:
                return []
            try:
                data = self._post(
                    "/search/metadata",
                    {"page": 1, "size": 1000, "withDeleted": True},
                )
                return _extract_objects(data)
            except Exception:
                self._asset_search_works = False
                return []
        if resource == "partners":
            objects: list[dict[str, Any]] = []
            seen: set[str] = set()
            for direction in ("shared-by", "shared-with"):
                try:
                    data = self._get("/partners", {"direction": direction})
                except Exception:
                    continue
                for obj in _extract_objects(data):
                    key = str(obj.get("id") or obj.get("userId") or obj)
                    if key not in seen:
                        seen.add(key)
                        objects.append(obj)
            return objects
        endpoints = {
            "tags": "/tags",
            "albums": "/albums",
            "people": "/people",
            "libraries": "/libraries",
            "memories": "/memories",
            "stacks": "/stacks",
            "shared_links": "/shared-links",
            "users": "/admin/users",
            "duplicates": "/duplicates",
        }
        path = endpoints.get(resource)
        if not path:
            return []
        try:
            return _extract_objects(self._get(path))
        except Exception:
            return []

    def _resource_ids(self, resource: str) -> set[str]:
        result: set[str] = set()
        for obj in self._resource_objects(resource):
            for key in ("id", "userId", "groupId"):
                if obj.get(key):
                    result.add(str(obj[key]))
                    break
        return result

    def snapshot(self) -> dict[str, dict[str, Any]]:
        resources = (
            "assets", "albums", "tags", "people", "libraries", "memories",
            "stacks", "shared_links", "users", "partners", "duplicates",
        )
        snap: dict[str, dict[str, Any]] = {}
        for resource in resources:
            ids = self._resource_ids(resource)
            obj = {"ids": ids, "count": len(ids)}
            if resource == "assets" and not self._asset_search_works:
                obj["error"] = "asset search snapshot unavailable"
            snap[resource] = obj
        return snap

    # -- preflight / tenant ------------------------------------------------

    def preflight(self, run_id: str, full: bool = True) -> list[str]:
        warnings: list[str] = []
        try:
            self.profile = self._get("/users/me") or {}
            self.own_user_id = str(self.profile.get("id") or "")
            if self.own_user_id:
                self.allowed_mutation_ids.add(self.own_user_id)
        except Exception as exc:
            warnings.append(f"profile lookup failed: {exc}")
        if full:
            self.snapshot_before = self.snapshot()
            if self.snapshot_before.get("assets", {}).get("error"):
                warnings.append("pre-run asset snapshot unavailable")
        tenant_enabled = os.getenv("AUDIT_TENANT", "true").lower() not in ("false", "0", "no")
        if tenant_enabled:
            try:
                self._setup_tenant(run_id)
            except Exception as exc:
                warnings.append(f"disposable second user setup failed: {exc}")
                self.tenant = None
        return warnings

    def _setup_tenant(self, run_id: str) -> None:
        second_user = os.getenv("AUDIT_SECOND_USER", "").strip()
        second_password = os.getenv("AUDIT_SECOND_PASSWORD", "").strip()
        # Tenant auth uses separate requests/clients so the admin session's
        # cookies/headers are never replaced by the disposable user's session.
        anonymous = httpx.Client(timeout=120.0, headers={"Content-Type": "application/json"})
        try:
            if second_user and second_password:
                login = anonymous.post(
                    f"{self.base_url}/api/auth/login",
                    json={"email": second_user, "password": second_password},
                ).json()
                user_id = str(login.get("userId") or "")
                access = str(login.get("accessToken") or "")
                created = False
            else:
                email = f"mcpaudit-{run_id}@example.test"
                password = secrets.token_urlsafe(18)
                user = self._post("/admin/users", {
                    "email": email,
                    "password": password,
                    "name": f"MCPAudit-{run_id}-user",
                })
                user_id = str(user.get("id") or "")
                login_response = anonymous.post(
                    f"{self.base_url}/api/auth/login",
                    json={"email": email, "password": password},
                )
                login = login_response.json() if login_response.status_code < 400 else {}
                access = str(login.get("accessToken") or "")
                created = True
            if not access:
                raise AuditError("tenant login did not return an access token")
            # Use a fresh client carrying the tenant JWT only (and the tenant
            # cookie jar from login).
            tenant_client = httpx.Client(
                timeout=120.0,
                headers={"Authorization": f"Bearer {access}", "Content-Type": "application/json"},
                cookies=anonymous.cookies,
            )
            key_response = tenant_client.post(
                f"{self.base_url}/api/api-keys",
                json={"name": f"MCPAudit-{run_id}-key", "permissions": ["all"]},
            )
            tenant_client.close()
            if key_response.status_code >= 400:
                raise AuditError(f"tenant API key creation failed: {key_response.status_code}")
            secret = str((key_response.json() or {}).get("secret") or "")
            if not secret:
                raise AuditError("tenant API key creation returned no secret")
            self.tenant = {"user_id": user_id, "created": created}
            self.tenant_api_key = secret
        finally:
            anonymous.close()
            self.client.cookies.clear()

    def tenant_token(self) -> str:
        return self.tenant_api_key

    def teardown_tenant(self) -> list[str]:
        errors: list[str] = []
        tenant = self.tenant
        if not tenant:
            return errors
        user_id = tenant.get("user_id", "")
        if tenant.get("created") and user_id:
            try:
                self._delete(f"/admin/users/{user_id}", {})
            except Exception as exc:
                errors.append(f"tenant user teardown failed: {exc}")
            try:
                remaining = self._resource_ids("users")
                if user_id in remaining:
                    errors.append("tenant user still present after teardown")
            except Exception as exc:
                errors.append(f"tenant teardown verification failed: {exc}")
        self.tenant = None
        self.tenant_api_key = ""
        return errors

    # -- residue -----------------------------------------------------------

    def residue(self, run_id: str) -> dict[str, Any]:
        prefix = f"MCPAudit-{run_id}-"
        after = self.snapshot()
        before = self.snapshot_before or {}
        counts: dict[str, int] = {}
        examples: dict[str, list[str]] = {}
        errors: dict[str, str] = {}
        for resource, obj in after.items():
            if obj.get("error"):
                errors[resource] = obj["error"]
                continue
            objects = self._resource_objects(resource)
            matches = []
            for item in objects:
                for key, value in item.items():
                    if key in ("password", "token", "secret", "accessToken", "refreshToken"):
                        continue
                    if isinstance(value, str) and prefix in value:
                        matches.append(str(item.get("id") or item.get("userId") or ""))
                        break
            # Never print names/emails in residue output; only counts/ids.
            counts[resource] = len(matches)
            if matches:
                examples[resource] = sorted(set(m for m in matches if m))[:5]
        count_diffs: dict[str, dict[str, int]] = {}
        missing_pre_existing: dict[str, list[str]] = {}
        for resource, obj in after.items():
            prev = before.get(resource)
            if not prev or obj.get("error") or prev.get("error"):
                continue
            if obj.get("count") != prev.get("count"):
                count_diffs[resource] = {"before": prev.get("count", 0), "after": obj.get("count", 0)}
            missing = sorted(prev.get("ids", set()) - obj.get("ids", set()))
            if missing:
                missing_pre_existing[resource] = missing[:10]
        side_effects: dict[str, str] = {}
        if "activities" not in before:
            side_effects["activities"] = (
                "GET /api/activities requires an albumId; activity fixtures are "
                "deleted per scenario and verified empty before album deletion."
            )
        return {
            "prefix": prefix,
            "counts": counts,
            "examples": examples,
            "errors": errors,
            "count_diffs": count_diffs,
            "missing_pre_existing": missing_pre_existing,
            "side_effects": side_effects,
        }

    def close(self) -> None:
        self.client.close()
