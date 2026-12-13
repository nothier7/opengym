#!/usr/bin/env bash
set -eu
cd "$(dirname "$0")"
if [ "$#" -eq 0 ] || [ "$1" = "--preview" ]; then
  if [ ! -x web/node_modules/.bin/vite ]; then npm --prefix web ci; fi
  VITE_API_BASE_URL=same-origin VITE_REHEARSAL=1 npm --prefix web run build -- --outDir dist-supabase
  export OPENGYM_WEB_DIST=dist-supabase
fi
exec uv run --python 3.12 --with-requirements api/requirements.txt python -m api.supabase "$@"
