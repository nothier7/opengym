#!/usr/bin/env bash
set -eu
cd "$(dirname "$0")"
if [ "$#" -eq 0 ]; then
  if [ ! -x web/node_modules/.bin/vite ]; then npm --prefix web ci; fi
  VITE_API_BASE_URL=same-origin VITE_REHEARSAL=1 npm --prefix web run build
fi
exec uv run --python 3.12 --with-requirements api/requirements.txt --with pgserver==0.1.4 python -m api.rehearsal "$@"
