"""Serving the built frontend (frontend/dist/) from the backend, so one server runs the whole app.

The frontend is a single-page app: `index.html` loads the JavaScript, and the browser's router
decides which page a URL shows. So the server answers page URLs such as `/review` or
`/vocabulary/3` with `index.html`, and real files such as `/assets/index-1a2b3c.js` with the file.
"""

import os

from starlette.exceptions import HTTPException
from starlette.responses import Response
from starlette.staticfiles import StaticFiles
from starlette.types import Scope

INDEX = "index.html"
# Vite puts a content hash in every file name under assets/, so a changed file gets a new name
# and browsers may keep these for a year. index.html keeps its name, so browsers must check it
# each time; otherwise they'd keep loading an old build after an update.
CACHE_FOREVER = "public, max-age=31536000, immutable"
CACHE_REVALIDATE = "no-cache"


class FrontendFiles(StaticFiles):
    """Static files with a fallback to index.html for page URLs.

    - A file that exists in the folder is served.
    - `/api` and `/api/...` paths that no API route matched are a 404 (JSON, like the API's own),
      so a mistyped API call never gets an HTML page back.
    - A missing file, meaning the last part of the path has a dot (`/assets/old.js`,
      `/missing.png`), is a 404.
    - Any other path is a page URL and gets index.html with status 200. The frontend shows its
      own "Page not found" for unknown pages (owner decision, #48).
    """

    async def get_response(self, path: str, scope: Scope) -> Response:
        parts = path.split(os.sep)
        if parts[0] == "api":
            raise HTTPException(status_code=404)
        if path == ".":
            path = INDEX
        try:
            response = await super().get_response(path, scope)
        except HTTPException as error:
            if error.status_code != 404 or "." in parts[-1]:
                raise
            path = INDEX
            response = await super().get_response(path, scope)

        if path == INDEX:
            response.headers["Cache-Control"] = CACHE_REVALIDATE
        elif parts[0] == "assets":
            response.headers["Cache-Control"] = CACHE_FOREVER
        return response
