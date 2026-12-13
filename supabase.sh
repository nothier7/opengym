#!/usr/bin/env bash
set -eu
cd "$(dirname "$0")"
if [ "$#" -eq 0 ] || [ "$1" = "--preview" ]; then
  if [ ! -x web/node_modules/.bin/vite ]; then npm --prefix web ci; fi
  preview=0
  if [ "${1:-}" = "--preview" ]; then preview=1; fi
  export OPENGYM_WEB_DIST=dist-live
  if [ "$preview" = 1 ]; then export OPENGYM_WEB_DIST=dist-supabase; fi
  VITE_PREVIEW="$preview" VITE_API_BASE_URL=same-origin VITE_REHEARSAL=1 npm --prefix web run build -- --outDir "$OPENGYM_WEB_DIST"
fi
exec uv run --python 3.12 --with-requirements api/requirements.txt python -m api.supabase "$@"
