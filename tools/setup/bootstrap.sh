#!/bin/sh
# Pone en marcha esta máquina sin contraseña ni permisos de administrador.
#
# Corre antes de que haya Python, por eso es un script de shell (sh en macOS y
# Linux, Git Bash en Windows):
#   1. uv: si no está, baja la versión fija de los releases oficiales de Astral
#      (github.com/astral-sh/uv), la compara con el sha256 publicado (escrito
#      abajo, igual que en tools/setup/downloads.json) y la deja en .tools/bin.
#   2. Python y sus dependencias: uv instala un Python propio (no toca el del
#      sistema) y crea .venv con las dependencias de pyproject.toml.
#   3. Lo demás que falte (git, ffmpeg, Node, Chromium): tools/setup/install.py,
#      con los argumentos que reciba este script.
#
# Uso, desde la raíz del repositorio:
#   sh tools/setup/bootstrap.sh                    instala lo que falte
#   sh tools/setup/bootstrap.sh --only ffmpeg      solo eso (después de Python)
#   sh tools/setup/bootstrap.sh --dry-run          dice qué haría, sin cambiar nada
#
# Sale con el código de install.py: 0 listo, 2 espera a la persona, 1 falló.

set -eu

UV_VERSION=0.13.10
PYTHON_VERSION=3.12

ROOT=$(cd "$(dirname "$0")/../.." && pwd)
TOOLS="$ROOT/.tools"
DRY_RUN=0
for arg in "$@"; do
  [ "$arg" = "--dry-run" ] && DRY_RUN=1
done

say() { printf '%s\n' "$*"; }
fail() { printf 'bootstrap: %s\n' "$*" >&2; exit 1; }

# ---------------------------------------------------------------- plataforma
os=$(uname -s)
case "$os" in
  Darwin) system=macos; exe='' ;;
  Linux) system=linux; exe='' ;;
  MINGW*|MSYS*|CYGWIN*) system=windows; exe='.exe' ;;
  *) fail "no conozco este sistema ($os)" ;;
esac
if [ "$system" = windows ]; then
  machine=${PROCESSOR_ARCHITEW6432:-${PROCESSOR_ARCHITECTURE:-$(uname -m)}}
else
  machine=$(uname -m)
fi
case "$machine" in
  arm64|aarch64|ARM64) arch=arm64 ;;
  x86_64|amd64|AMD64) arch=x64 ;;
  *) fail "no conozco esta arquitectura ($machine)" ;;
esac

# Los mismos valores que "uv" en tools/setup/downloads.json (test_install.py lo verifica).
case "$system-$arch" in
  macos-arm64) asset=uv-aarch64-apple-darwin.tar.gz; sha=e419bf07533bdbf48795fc793601c834dd79db57a8c49ce8e25cfe3a8639958d ;;
  macos-x64) asset=uv-x86_64-apple-darwin.tar.gz; sha=153e03197588204c04fc4c81cc4bafbfa4280222a385e4ee36a87aeec0ae63b4 ;;
  windows-x64) asset=uv-x86_64-pc-windows-msvc.zip; sha=297b3881fe1adfb922becc2c1613202abb41dc83ea5ff43d472aa087ca1f8683 ;;
  windows-arm64) asset=uv-aarch64-pc-windows-msvc.zip; sha=f223bcd3fa010174ffeeb885cc1d5334bb81388640c65baa5b8b42b47017337e ;;
  linux-x64) asset=uv-x86_64-unknown-linux-gnu.tar.gz; sha=bf65ac1a0af10f92c522d91ac096c7c0a39657647b155577e7836c2cbbb4526c ;;
  linux-arm64) asset=uv-aarch64-unknown-linux-gnu.tar.gz; sha=14590f644805a6234ffe071154340669e38137f38e60aa9629690119704107d2 ;;
esac
url="https://github.com/astral-sh/uv/releases/download/$UV_VERSION/$asset"

sha256_of() {
  if command -v shasum >/dev/null 2>&1; then shasum -a 256 "$1" | cut -d' ' -f1
  elif command -v sha256sum >/dev/null 2>&1; then sha256sum "$1" | cut -d' ' -f1
  else fail "no encuentro shasum ni sha256sum para verificar la descarga"
  fi
}

# ------------------------------------------------------------------------ uv
UV=''
if [ -x "$TOOLS/bin/uv$exe" ]; then
  UV="$TOOLS/bin/uv$exe"
elif command -v uv >/dev/null 2>&1; then
  UV=$(command -v uv)
fi

if [ -z "$UV" ]; then
  if [ "$DRY_RUN" = 1 ]; then
    say "[simulado] uv $UV_VERSION: bajar $url, verificar sha256 $sha, dejarlo en .tools/bin"
  else
    say "Instalando uv $UV_VERSION en .tools/bin…"
    command -v curl >/dev/null 2>&1 || fail "no encuentro curl para bajar uv"
    mkdir -p "$TOOLS/downloads" "$TOOLS/bin"
    archive="$TOOLS/downloads/$asset"
    curl -fL --retry 2 -sS -o "$archive.part" "$url" || fail "no se pudo bajar $url"
    actual=$(sha256_of "$archive.part")
    if [ "$actual" != "$sha" ]; then
      rm -f "$archive.part"
      fail "el sha256 de $asset no coincide con el publicado (se esperaba $sha, llegó $actual); se borró sin instalar"
    fi
    mv "$archive.part" "$archive"
    unpack="$TOOLS/downloads/uv-unpack"
    rm -rf "$unpack"; mkdir -p "$unpack"
    case "$asset" in
      *.tar.gz) tar -xzf "$archive" -C "$unpack" ;;
      *.zip)
        if command -v unzip >/dev/null 2>&1; then unzip -q -o "$archive" -d "$unpack"
        else "${SYSTEMROOT:-/c/Windows}/System32/tar.exe" -xf "$archive" -C "$unpack"
        fi ;;
    esac
    for name in uv uvx; do
      found=$(find "$unpack" -type f -name "$name$exe" | head -n 1)
      [ -n "$found" ] || fail "no encontré $name$exe dentro de $asset"
      mv -f "$found" "$TOOLS/bin/$name$exe"
      chmod 755 "$TOOLS/bin/$name$exe"
    done
    rm -rf "$unpack" "$archive"
    UV="$TOOLS/bin/uv$exe"
    "$UV" --version >/dev/null || fail "uv quedó en .tools/bin pero no arranca"
  fi
fi

# ------------------------------------------------- Python y sus dependencias
if [ "$system" = windows ]; then venv_python="$ROOT/.venv/Scripts/python.exe"; else venv_python="$ROOT/.venv/bin/python"; fi

if [ "$DRY_RUN" = 1 ]; then
  if [ -x "$venv_python" ]; then
    say "[simulado] uv sync --inexact (las dependencias de Python en el .venv que ya existe)"
  else
    say "[simulado] uv python install $PYTHON_VERSION y uv sync (un Python propio y .venv con las dependencias)"
  fi
  if [ -n "$UV" ] && [ -x "$venv_python" ]; then
    cd "$ROOT" && exec "$venv_python" tools/setup/install.py run "$@"
  fi
  say "[simulado] después: python tools/setup/install.py run $*"
  exit 0
fi

cd "$ROOT"
if [ -x "$venv_python" ]; then
  say "Actualizando las dependencias de Python en .venv…"
  # --inexact: no saca nada que ya esté instalado (por ejemplo, las librerías de la GPU).
  "$UV" sync --inexact
else
  say "Instalando Python $PYTHON_VERSION (propio del estudio, no toca el del sistema) y las dependencias…"
  "$UV" python install "$PYTHON_VERSION"
  "$UV" sync --python "$PYTHON_VERSION"
fi

# -------------------------------------------------------------- lo demás
exec "$venv_python" tools/setup/install.py run "$@"
