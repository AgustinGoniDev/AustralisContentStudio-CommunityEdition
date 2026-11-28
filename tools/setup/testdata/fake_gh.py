"""
Un gh de prueba para test_github.py: nunca sale a la red ni toca una cuenta.

Guarda su estado en la carpeta de FAKE_GH_STATE:
  logged            existe cuando el login terminó
  authorize         lo crea la prueba para «confirmar el código en el navegador»
  remotes/<n>.git   el repositorio «creado en GitHub», un repositorio desnudo local
  calls.jsonl       cada llamada, con sus argumentos
"""

import json
import os
import subprocess
import sys
import time
from pathlib import Path

STATE = Path(os.environ['FAKE_GH_STATE'])
USER = {'login': 'persona-de-prueba', 'id': 4242, 'name': 'Persona de Prueba'}


def main(argv: list[str]) -> int:
    STATE.mkdir(parents=True, exist_ok=True)
    with (STATE / 'calls.jsonl').open('a', encoding='utf-8') as log:
        log.write(json.dumps(argv) + '\n')
    if argv[:1] == ['--version']:
        print('gh version 0.0.0-prueba')
        return 0
    if argv[:2] == ['auth', 'status']:
        if (STATE / 'logged').exists():
            print(f'Logged in to github.com account {USER["login"]}')
            return 0
        print('You are not logged into any GitHub hosts.', file=sys.stderr)
        return 1
    if argv[:2] == ['auth', 'login']:
        assert '--web' in argv, 'sin terminal, el login tiene que ser --web'
        print('! First copy your one-time code: ABCD-1234', file=sys.stderr, flush=True)
        print('Open this URL to continue in your web browser: https://github.com/login/device', file=sys.stderr,
              flush=True)
        deadline = time.monotonic() + 60
        while time.monotonic() < deadline:
            if (STATE / 'authorize').exists():
                (STATE / 'logged').write_text('ok', encoding='utf-8')
                print(f'✓ Logged in as {USER["login"]}', file=sys.stderr, flush=True)
                return 0
            time.sleep(0.2)
        return 1
    if argv[:2] == ['api', 'user']:
        if not (STATE / 'logged').exists():
            return 1
        print(json.dumps(USER))
        return 0
    if argv[:2] == ['repo', 'view']:
        name = argv[2].split('/')[-1]
        return 0 if (STATE / 'remotes' / f'{name}.git').exists() else 1
    if argv[:2] == ['repo', 'create']:
        name = argv[2]
        assert '--private' in argv, 'el repositorio de la persona tiene que ser privado'
        remote = STATE / 'remotes' / f'{name}.git'
        remote.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(['git', 'init', '--bare', '--quiet', str(remote)], check=True)
        remote_name = argv[argv.index('--remote') + 1]
        subprocess.run(['git', 'remote', 'add', remote_name, remote.as_posix()], check=True)
        print(f'https://github.com/{USER["login"]}/{name}')
        return 0
    if argv[:2] == ['auth', 'git-credential']:
        return 0
    print(f'fake gh: no conozco {argv}', file=sys.stderr)
    return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
