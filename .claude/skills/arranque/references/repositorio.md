# Tu copia y tu repositorio

Dos momentos del arranque: al principio, que nada de lo que haga la persona pueda ir al repositorio
del estudio; al cierre, guardar su marca en un repositorio privado suyo, si quiere. **Sin GitHub
todo anda igual**, en su computadora.

La herramienta es `tools/setup/github.py`. Cada paso dice qué hizo; `--dry-run` dice qué haría.

## Al principio (fase 1): el estudio pasa a ser «upstream»

```bash
python tools/setup/github.py upstream
```

- Si `origin` es el repositorio del estudio (la persona lo clonó con GitHub Desktop, o se lo
  clonaron), lo renombra a `upstream` y le apaga el push: de ahí se traen las actualizaciones, y un
  `git push` ahí falla.
- Si la carpeta no es un repositorio (se bajó como ZIP), lo crea, suma `upstream` y, si la copia es
  igual a una versión publicada del estudio, la engancha con su historia. Si no puede, hace un primer
  commit con todo, y para eso necesita con qué nombre firmar: preguntale cómo se llama y corré
  `python tools/setup/github.py identidad --nombre "<su nombre>"`, y de nuevo `upstream`.
- Si `origin` ya es un repositorio suyo, no toca nada.

Es local y no pide cuenta: no hace falta preguntar. Decilo en una línea: «Dejé el repositorio del
estudio como fuente de actualizaciones; tu trabajo nunca se sube ahí.»

Si falta git, este paso espera a que `/chequeo` lo instale (en Mac, la ventana de Apple).

## Al cierre (fase 5): su repositorio privado

Preguntá una sola cosa: **«¿Querés guardar tu marca en tu cuenta de GitHub, en un repositorio
privado? Así tenés copia y la podés usar en otra computadora.»** Si dice que no, o que no tiene
cuenta, se guarda solo en su computadora (un commit) y listo.

Con su sí:

1. **La GitHub CLI.** `python tools/setup/github.py estado` dice si está. Si no:
   `python tools/setup/install.py run --only gh` (la deja en `.tools/bin`, sin contraseña).
2. **El login, por el navegador.** Corré:

   ```bash
   python tools/setup/github.py login start
   ```

   Lanza el login de GitHub en segundo plano, imprime `CÓDIGO: XXXX-XXXX` y abre
   `https://github.com/login/device` en el navegador. Mostrale el código **grande y solo**, en su
   propia línea, y decile: «Pegá este código en la página que se abrió y aceptá que «GitHub CLI» acceda
   a tu cuenta. Si te pide entrar a GitHub, entrá con tu usuario.» Si el navegador no se abrió, dale
   el link.

   Enseguida, sin esperar a que conteste:

   ```bash
   python tools/setup/github.py login wait
   ```

   con un tiempo de espera de diez minutos. Termina cuando la persona autoriza («GitHub conectado
   como …»). Si sale con 4, todavía no autorizó: preguntale si pudo y volvé a correr `login wait`. Si
   sale con 1, el código venció (dura quince minutos) o se canceló: empezá de nuevo con
   `login start`. Si ya estaba conectado, `login start` lo dice y se sigue.
3. **El nombre.** Proponé uno (`mi-estudio`, o el de su marca en minúsculas con guiones) y preguntá
   si le sirve. Solo letras sin tilde, números, guiones y puntos.
4. **Crear y subir**:

   ```bash
   python tools/setup/github.py crear <nombre>
   ```

   Crea el repositorio **privado** en su cuenta, lo deja como `origin`, configura git para usar ese
   login solo en esta carpeta (no toca la configuración global), firma los cambios con su usuario de
   GitHub si no había firma y empuja. Al terminar, dale el link de su repositorio.

Antes del paso 4 tiene que estar hecho el commit de su marca (ver la fase 5 de `SKILL.md`): así lo
primero que sube es su trabajo.

| Lo que pasa | Qué hacer |
|---|---|
| `crear` dice «Ya existe … en tu cuenta» | Otro nombre |
| `crear` dice «Ya tenés un origin propio» | Ya está creado: `python tools/setup/github.py push` sube lo último |
| `push` dice que `origin` es el repositorio del estudio | Corré `upstream` primero; nunca empujes ahí a mano |
| El push falla por permisos | El login no quedó: `github.py login start` de nuevo |
| No tiene cuenta de GitHub | Puede crearla en `https://github.com/signup` (gratis) y volver, o seguir sin GitHub |

## Después del arranque

Cada vez que la persona quiera guardar lo que hizo («guardá mi marca», «subí los cambios»): un commit
con lo de `brand/`, `method/` y `config.json`, y `python tools/setup/github.py push`. Nunca `git push`
a `upstream`.
