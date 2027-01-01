# 蕾姆壁纸馆 implementation contract

Local Windows desktop app: Python standard-library HTTP server on 127.0.0.1, SQLite metadata, Pillow thumbnails, pywebview native window. Frontend vanilla HTML/CSS/JS served from `web/`. No remote service, upload, or CDN. Core B scope includes automatic stable-file scanning, nested folders, search/filter/sort, favorites/albums, batch edit, history, Windows apply, version groups/comparison, desktop simulation, open folder/copy path/trash.

## Ownership
- backend agent: `library.py`, `server.py`, `windows_integration.py`, backend unit tests.
- frontend agent: `web/index.html`, `web/style.css`, `web/app.js`.
- root: `desktop.py`, launchers, requirements, docs, integration/visual QA, reference assets.

## Server integration
`server.create_server(base_dir: Path, data_dir: Path | None = None, library_dir: Path | None = None, port: int = 0) -> HTTPServer`.
Returned server exposes `library` store, `token` random session token and `close()` that shuts down scanner and HTTP server (or document stop hook). Caller runs serve_forever in a daemon thread. For headless QA `python server.py --port 8766 [--data-dir DIR] [--library-dir DIR]`.
Bind only loopback. HTML injects `<meta name="api-token" content="...">` (template placeholder `__API_TOKEN__`). Mutations need `X-App-Token` header and JSON content type; validate host/origin. No wildcard CORS. Prevent path traversal. Image access only by indexed id.

## JSON API
All errors `{error: "readable Chinese message"}` with non-2xx status. IDs strings, timestamps ISO 8601 UTC. Always parse JSON body. Responses as below.

- GET `/api/state` -> `{items: Item[], albums: Album[], folders: Folder[], history: History[], stats: {total,favorites,pending}, scan: {running,last_scan,error}, screen: {width,height}, current_id: string|null}`. Poll every 4s, don't reset selection or modal. Background scan every ~3s; new/changed files require stable size+mtime across scans and successful image decode. Missing files flagged not deleted from metadata.
- POST `/api/scan` `{}` -> `{ok:true}` trigger scan.
- POST `/api/folders` `{path:string}` -> `{ok:true}` add existing folder.
- POST `/api/folders/remove` `{id:string}` -> `{ok:true}` unwatch (never delete images).
- POST `/api/albums` `{name:string}` -> Album.
- POST `/api/albums/delete` `{id:string}` -> `{ok:true}` metadata only.
- POST `/api/items/update` `{ids:string[],favorite?:boolean,reviewed?:boolean,tags?:string[],album_ids?:string[],group_id?:string|null,title?:string,version_label?:string,notes?:string,source?:string}` -> `{ok:true}`; omitted fields unchanged; tags/album_ids replace only explicitly supplied fields.
- POST `/api/groups` `{ids:string[],name?:string}` -> `{group_id:string}` manually associate >=2 images; don't infer grouping from filename automatically. Member `group_id` can be cleared via update.
- POST `/api/apply` `{id:string,mode:"fill"|"fit"|"stretch"|"center"|"tile"}` -> `{ok:true}` Windows setting + record history ONLY on success, useful failure. No actual apply in unattended tests; mock Windows boundary.
- POST `/api/reveal` `{id:string}` -> `{ok:true}` Explorer select file.
- POST `/api/trash` `{ids:string[]}` -> `{ok:true,trashed:string[],errors:[]}` after UI confirmation; only Send2Trash, no permanent-delete fallback.
- GET `/media/{id}?thumb=1` cached thumbnail (max 640 wide); `/media/{id}` original.
- Static `/assets/` within `web/assets/`.

Item `{id,path,filename,title,width,height,size,format,added_at,modified_at,favorite:boolean,reviewed:boolean,tags:string[],album_ids:string[],group_id:string|null,version_label:string,notes:string,source:string,missing:boolean}`.
Album `{id,name,count}`. Folder `{id,path,exists:boolean}`. History `{id,item_id,title,applied_at,mode}` newest first.
Sidecar optional `image.ext.json` recognizes title,tags,group,version_label,notes,source on first import (validate safe types); do not overwrite subsequent user edits. Document it.

## Visual intent
Chinese minimal gallery: ice blue/pink-white frosted shell, dark navy typography, subtle pale pink accents. Large imagery owns center, thin sidebar with an abstract orbit mark (avoid repeated character artwork), compact decorative header (no giant hero/dashboard). Keep only one sidebar entry for all wallpapers; place all/favorites/pending as compact top tabs. Grid size control and full image thumbnails (contain or deliberate cover with full preview), right detail drawer, full-screen lightbox with zoom/pan/keyboard arrows, compare slider for version group/two selected images, desktop simulator with fit/fill mode and mock taskbar/icons toggle. Keep albums, recent and history out of the primary UI while backend may retain metadata for compatibility. A selected default display mode in the header makes “set wallpaper” one click with no repeated modal. Responsive 1440x900 and 1000x700, usable 800px. Respect reduced motion. All buttons functional, accessible labels, loading/error/empty states, avoid browser prompt/confirm use styled dialogs.

Default folders project `壁纸/` (initially empty, users place files there). Reference illustration assets copied separately by root to `web/assets/rem-pool-wide.png`, `web/assets/rem-chibi.png`. No fake library items in real data. Provide empty state with add directory/default path. Root uses a temporary fixture library for screenshot/test only.
