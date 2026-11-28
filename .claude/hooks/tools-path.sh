#!/bin/sh
# Hook de inicio de sesión (SessionStart, en .claude/settings.json).
#
# Pone primero en el PATH de los comandos que corre Claude el Python del estudio
# (.venv) y los programas que instaló tools/setup/install.py sin contraseña
# (.tools/bin, .tools/node). Así `python`, `ffmpeg`, `node` y `uv` son los del
# estudio aunque la máquina no los tenga, también si se instalan a mitad de la
# sesión: la línea se evalúa antes de cada comando.
#
# Solo escribe en el archivo que Claude Code le pasa en CLAUDE_ENV_FILE. No
# instala nada, no lee nada más y no toca la configuración del sistema.

[ -n "${CLAUDE_ENV_FILE:-}" ] || exit 0
root=$(cd "$(dirname "$0")/../.." 2>/dev/null && pwd) || exit 0

printf 'export PATH="%s/.venv/bin:%s/.venv/Scripts:%s/.tools/bin:%s/.tools/node/bin:%s/.tools/node:$PATH"\n' \
  "$root" "$root" "$root" "$root" "$root" >> "$CLAUDE_ENV_FILE"
exit 0
