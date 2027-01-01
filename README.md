# Immich MCP Server

This repository contains a Model Context Protocol (MCP) server that acts
as a secure, multi-tenant proxy between an AI Assistant and the Immich
backend API. It exposes **135 MCP tools** covering 16 resource domains
with full CRUD, search, timeline, map, and relationship management.

## ✨ Features

- **🔑 Identity Passthrough** — Extracts the `Authorization: Bearer <token>`
  header from incoming HTTP requests and forwards it to the Immich API
  without server-side authentication.
- **👥 Multi-Tenancy** — Uses Python `contextvars` to maintain thread-safe
  user identity isolation, ensuring all AI-driven actions are scoped to
  the authenticated user's permissions.
- **📊 Full Immich Coverage** — 135 tools mapped to Immich API endpoints
  across 16 resource domains.
- **⚡ TOON Optimization** — Bulk list responses are automatically compressed
  using TOON (Token-Optimized Object Notation) to reduce token consumption
  and maximize context window efficiency.
- **🚀 Efficient Gets** — GET responses return only commonly used fields by
  default. Full objects are available via an `include_all_fields` flag.
- **🧪 Comprehensive Testing** — 161 automated tests covering all tool
  domains, run via the test runner pipeline.
- **🏷️ Tool Annotations** — All tools expose standard MCP ToolAnnotations hints (readOnlyHint, destructiveHint, idempotentHint, openWorldHint). The tags field carries grouping metadata (basic/primary/advanced + immich).

## 🔧 Environment Variables

| Variable | Required | Description |
|----------|----------|-------------|
| `IMMICH_BASE_URL` | Yes | Docker-internal URL of the Immich server (e.g. `http://immich-app:2283`). |
| `MCP_SERVER_PORT` | Yes | Port number the MCP server listens on |
| `ALLOW_ALL_AGGREGATE` | No | When `true`, aggregate listing tools honor the `include_all_fields` parameter. When `false` (default), the parameter is silently forced to `False` for aggregate list operations. |
| `IS_STATEFUL` | No | When `true`, uses stateful Streamable HTTP with session tracking. When `false` (default), uses stateless mode. |
| `IMMICH_PUBLIC_URL` | No | Public-facing base URL of the Immich server (e.g. `https://immich.example.com`). Used to construct user-accessible URLs for thumbnails, originals, and profile images. Defaults to `IMMICH_BASE_URL` if not set. |

## 📦 Installation & Local Development

1. Ensure you have Python 3.12+ installed.
2. Install dependencies:
    ```bash
    pip install fastmcp httpx pydantic uvicorn toon-mcp-server
    ```
3. Run the server:
    ```bash
    export IMMICH_BASE_URL=http://immich-app:2283
    export MCP_SERVER_PORT=80
    python -m src.main
    ```

## 🐳 Docker Deployment

Build and run the server using Docker:

```bash
docker build -t immich-mcp:latest .
docker run -d --name immich-mcp \
    -e IMMICH_BASE_URL="http://immich-app:2283" \
    -e IMMICH_PUBLIC_URL="https://immich.example.com" \
    -e MCP_SERVER_PORT=80 \
    -p 80:80 \
    immich-mcp:latest
```

The MCP server serves at `http://immich-mcp:80/mcp` (Streamable HTTP).

## ⚠️ Important Notes

- **📋 `include_all_fields`** — Available on record GET, list, and
  domain/search tools that return records; controls whether all available
  fields are included in responses (defaults to `False`). Single-record GET
  and domain/search tools pass it through directly; aggregate list tools
  honor it only when `ALLOW_ALL_AGGREGATE=true`. It is not exposed on
  create/update/delete tools and is omitted from URL-only/reference tools
  (`get_asset_exif`, `get_asset_thumbnail_url`, `get_asset_original_url`,
  `get_asset_video_url`, `get_person_thumbnail_url`,
  `get_user_profile_image_url`).
- **🔒 `ALLOW_ALL_AGGREGATE`** — Controls whether aggregate listing tools respect the `include_all_fields` parameter. When set to `false` (default), all aggregate list operations silently return only default fields regardless of the caller's request.
- **⚡ TOON Compression** — All bulk list responses are automatically
  compressed using TOON to reduce token consumption by 30–60%.
- **📝 Required Fields & Defaults** — Each `create_*` tool requires specific
  key fields. All other fields default to empty strings or reasonable values.
  The owner/user assignment field is automatically set to the authenticated
  user for most resources.

## 🧪 Semantic Audit

The repository ships a live semantic audit suite in `src/audit/` that talks
to the running MCP endpoint over Streamable HTTP JSON-RPC, decodes TOON
responses, and checks metadata, CRUD round-trips, projection and the
`ALLOW_ALL_AGGREGATE` gate, pagination bounds, ISO date classes, error
behavior, cross-tool consistency, fixture cleanup, and residue.

```bash
# Metadata/schema checks only (no token required)
python -m src.audit.runner --l0

# List registered domains
python -m src.audit.runner --list-domains

# Run selected domains
python -m src.audit.runner --domain schema,assets,albums

# Full run with coverage and residue gates (reports written outside the repo)
python -m src.audit.runner --all --report /tmp/immich-audit.md --json /tmp/immich-audit.json

# Optional helper self-test
python -m src.audit.selftest
```

Environment variables:

| Variable | Required | Description |
|----------|----------|-------------|
| `MCP_URL` | No | MCP endpoint; defaults to `http://localhost:${MCP_SERVER_PORT}/mcp`. |
| `API_KEY` | Yes (live runs) | Immich API key sent as the Bearer token. Not required for `--l0`. |
| `MCP_SERVER_PORT` | No | Used for the default URL when `MCP_URL` is unset. |
| `ALLOW_ALL_AGGREGATE` | No | Fingerprinted and used by projection checks (both modes documented). |
| `AUDIT_TENANT` | No | Set to `false` to skip disposable user creation. |
| `AUDIT_SECOND_USER` / `AUDIT_SECOND_PASSWORD` | No | Optional second-user credentials for sharing/isolation checks; a disposable user is created when unset. |

Reports are written to the paths given by `--report` / `--json` (defaults
under `/tmp`) and are never committed. `--all` enforces full coverage: every
live tool must be declared by a contract, every declared tool must be called
(unknown contract tools fail), and every nested object input parameter must
be exercised; any FAIL, coverage violation, or residue exits non-zero.
Documented SKIP categories cover external capabilities that the disposable
stack cannot exercise (for example server-side smart-search model inference,
reverse-geocoding provider data, and duplicate-group detection when no
duplicate fixture exists). Fixtures use the `MCPAudit-{run_id}-` prefix and
are cleaned up on success and failure.

## 🛠️ API Tool Mapping

The server implements 135 MCP tools organized into the following categories:

### 🖼️ Asset Management (24 tools)

- `list_all_assets` — List every photo, video, and audio file in the library
- `list_all_photos` — List all photo (IMAGE) assets
- `list_all_videos` — List all video (VIDEO) assets
- `list_all_other` — List all OTHER assets (audio, sidecar `.xmp`, unrecognized)
- `get_asset_by_id` — Get a single asset by ID
- `get_asset_statistics` — Get asset statistics
- `get_asset_exif` — Get EXIF data for an asset
- `get_asset_ocr` — Get OCR data for an asset
- `get_asset_metadata` — Get metadata for an asset
- `get_asset_metadata_by_key` — Get a specific metadata key
- `get_asset_edits` — Get edit history
- `get_asset_thumbnail_url` — Get thumbnail URL
- `get_asset_original_url` — Get original file URL
- `get_asset_video_url` — Get video playback URL
- `update_asset` — Update an asset
- `update_asset_edits` — Apply edits to an asset
- `update_asset_metadata` — Update asset metadata
- `delete_assets` — Delete assets
- `bulk_update_assets` — Update multiple assets
- `copy_asset` — Copy asset metadata
- `upload_asset` — Upload an asset from base64 data
- `list_assets_by_tag` — List assets that have a specific tag
- `list_assets_by_album` — List all assets in an album
- `list_assets_by_memory` — List all assets in a memory

### 💿 Album Management (11 tools)

- `list_all_albums` — List all albums
- `get_album_by_id` — Get a single album
- `create_album` — Create a new album
- `update_album` — Update an album
- `delete_album_by_id` — Delete an album
- `add_assets_to_album` — Add assets to an album
- `remove_assets_from_album` — Remove assets from an album
- `share_album_with_users` — Share album with users
- `remove_user_from_album` — Remove user from album
- `get_album_statistics` — Get album statistics
- `list_album_map_markers` — Get album map markers

### 🏷️ Tag Management (9 tools)

- `list_all_tags` — List all tags
- `get_tag_by_id` — Get a single tag
- `create_tag` — Create a tag
- `update_tag` — Update a tag
- `delete_tag_by_id` — Delete a tag
- `upsert_tags` — Upsert tags by name
- `tag_assets` — Tag assets
- `tag_assets_by_tag` — Tag assets with a specific tag
- `untag_assets` — Remove tag from assets

### 👤 People & Faces (12 tools)

- `list_all_people` — List all people
- `get_person_by_id` — Get a single person
- `create_person` — Create a person
- `update_person` — Update a person
- `delete_person_by_id` — Delete a person
- `merge_people` — Merge people
- `get_person_statistics` — Get person statistics
- `get_person_thumbnail_url` — Get person thumbnail URL
- `list_faces_by_asset` — Get faces for an asset
- `create_face` — Create a face annotation on an asset
- `reassign_face` — Reassign a face to a different person
- `delete_face` — Delete a face

### 📚 Library Management (8 tools)

- `list_all_libraries` — List all libraries
- `get_library_by_id` — Get a single library
- `create_library` — Create a library
- `update_library` — Update a library
- `delete_library_by_id` — Delete a library
- `run_job` — Run a background job once (e.g. `duplicateDetection`)
- `scan_library` — Scan a library
- `get_library_statistics` — Get library statistics

### 💭 Memory Management (8 tools)

- `list_all_memories` — List all memories
- `get_memory_by_id` — Get a single memory
- `create_memory` — Create a memory
- `update_memory` — Update a memory
- `delete_memory_by_id` — Delete a memory
- `add_assets_to_memory` — Add assets to a memory
- `remove_assets_from_memory` — Remove assets from a memory
- `get_memory_statistics` — Get memory statistics

### 🗃️ Stack Management (6 tools)

- `list_all_stacks` — List all stacks
- `get_stack_by_id` — Get a single stack
- `create_stack` — Create a stack
- `update_stack` — Update a stack
- `delete_stack_by_id` — Delete a stack
- `remove_asset_from_stack` — Remove asset from stack

### 🔗 Shared Link Management (7 tools)

- `list_all_shared_links` — List all shared links
- `get_shared_link_by_id` — Get a shared link
- `create_shared_link` — Create a shared link
- `update_shared_link` — Update a shared link
- `delete_shared_link_by_id` — Delete a shared link
- `add_assets_to_shared_link` — Add assets to a shared link
- `remove_assets_from_shared_link` — Remove assets from a shared link

### 📋 Activity Management (4 tools)

- `list_all_activities` — List activities
- `get_activity_statistics` — Get activity statistics
- `create_activity` — Create an activity
- `delete_activity_by_id` — Delete an activity

### 🤝 Partner Management (4 tools)

- `list_all_partners` — List partners
- `create_partner` — Add a partner
- `update_partner` — Update partner visibility
- `delete_partner_by_id` — Remove a partner

### 🖥️  Server (11 tools)

- `get_server_ping` — Ping the server
- `get_server_version` — Get server version
- `get_server_about` — Get server info
- `get_server_config` — Get server configuration
- `get_server_features` — Get feature flags
- `get_server_statistics` — Get server statistics
- `get_server_storage` — Get storage information
- `get_server_media_types` — Get supported media types
- `get_server_version_check` — Get version check status
- `list_server_version_history` — Get version history
- `get_server_apk_links` — Get APK download links

### 🔍 Search (9 tools)

- `search_metadata` — Search assets by metadata
- `search_smart` — Smart (CLIP) search
- `search_random` — Get random assets
- `search_suggestions` — Get search suggestions
- `search_explore` — Explore data by city
- `search_cities` — Assets grouped by city
- `search_person` — Search people by name
- `search_places` — Search places by name
- `list_assets_by_people` — List assets for specific people

### 🗺️  Timeline & Map (4 tools)

- `list_time_buckets` — Get timeline buckets
- `list_time_bucket_assets` — Get assets in a time bucket
- `list_map_markers` — Get geolocation markers
- `reverse_geocode` — Reverse geocode coordinates

### 🔄 Duplicates & Trash (5 tools)

- `list_all_duplicates` — List duplicate groups
- `dismiss_duplicate_group` — Dismiss a duplicate group
- `empty_trash` — Empty trash
- `restore_trash` — Restore all trashed assets
- `restore_trash_assets` — Restore specific trashed assets

### ⚙️  System Config (3 tools)

- `get_system_config` — Get system configuration
- `get_system_config_defaults` — Get configuration defaults
- `get_storage_template_options` — Get storage template options

### 👥 User & Account (10 tools)

- `list_all_users` — List all users
- `get_user_by_id` — Get a user by ID
- `get_my_user_info` — Get current user info
- `update_my_user` — Update current user
- `get_my_preferences` — Get user preferences
- `update_my_preferences` — Update preferences
- `get_user_profile_image_url` — Get profile image URL
- `delete_my_onboarding` — Reset onboarding
- `create_user` — Create a new user
- `delete_user` — Delete a user
