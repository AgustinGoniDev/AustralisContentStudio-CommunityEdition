---
name: mejorar-capacidad
description: "Trigger: mejorá la capacidad X, esta skill no está funcionando bien, por qué falla siempre X, los clips siempre salen con lo mismo, revisá cómo viene X, /mejorar-capacidad. Junta la evidencia real de una capacidad —lo que se aprobó, lo que se rechazó, lo que la persona dijo de cada pieza y lo que se corrigió a mano— y propone un cambio concreto con esa evidencia: un diff a su SKILL.md o una regla nueva en brand/reglas.md. Propone; aplica solo lo que la persona aprueba. NO es para crear una capacidad nueva (capacidad) ni para conectar un servicio (agregar-conexion)."
license: MIT
metadata:
  author: australis-ai
  version: "1.1"
---

# Mejorar una capacidad con la evidencia de su uso

Una capacidad se mejora con lo que pasó cuando se usó, no con lo que a alguien le parece que
debería decir. Esta capacidad junta esa evidencia y propone un cambio concreto.

**Proponés; no aplicás por tu cuenta.** El `SKILL.md` de una capacidad y `brand/reglas.md` definen
cómo trabaja el estudio. Cambiarlos sin que la persona lea el cambio es la clase de degradación
silenciosa que el resto del sistema evita. Con su sí explícito, en esta conversación, lo aplicás vos.

## Input

El nombre de una capacidad. Si no te lo dan, corré `python tools/content/feedback.py piezas` y
`python tools/content/feedback.py clips`, mirá de qué capacidad hay más feedback y preguntá cuál le
molesta.

También llegás acá desde la regla de `CLAUDE.md`, «El feedback de la persona», cuando un comentario
se repite: ahí ya viene la capacidad y el comentario que la disparó.

## Paso 1 — Juntar la evidencia

Todo sale de archivos o de un caso concreto que la persona nombra; nada de memoria:

| Fuente | Qué sacar |
|---|---|
| `python tools/content/feedback.py piezas --capacidad <slug>` | Lo que la persona dijo en el chat de cada pieza que hizo la capacidad (`feedback.jsonl` de cada carpeta, `docs/workspace.md`): sus palabras, qué se cambió al rehacer y si ya quedó como regla. Es la señal más directa que hay. Solo lee |
| `python tools/content/feedback.py clips [--slug <slug>]` | Para `sacar-clips` y `armar-clips`: los veredictos del panel (`aprobado`, `rechazado`, con la nota que dejó la persona, y los veredictos anteriores del mismo clip con sus notas) y los momentos que sacó del plan antes de montar (`incluido: false`, con la razón por la que se habían elegido). Solo lee |
| `workspace/clips/<slug>/momentos.json` | El plan tal como quedó: un título que la persona reescribió en el editor del panel no se distingue del original, así que no cuenta como corrección salvo que ella lo diga |
| `workspace/.panel/bitacora.jsonl` | Las corridas del panel: cuáles fallaron y con qué detalle |
| Lo que dejó la capacidad y lo que quedó | Un borrador en `workspace/` (un email, un guion en `video.md`, un post) contra la versión que la persona publicó o corrigió, si tiene las dos. La diferencia es exactamente lo que la capacidad no supo hacer |
| Lo que cuenta la persona | Solo con un caso concreto: qué pieza, qué tuvo que cambiar. Se anota como «según la persona», con la pieza |
| `.claude/skills/<slug>/SKILL.md` y sus `references/` | Lo que la capacidad dice hoy |
| `git log -p -- .claude/skills/<slug>/` | Los cambios que ya se le hicieron: no se vuelve a proponer lo que ya se probó y se revirtió |
| `brand/reglas.md` | Las reglas que ya valen para su destino (abajo). Ganan sobre la skill: lo que ya dicen no se propone de nuevo, y un patrón que una regla ya cubre no es un hallazgo |
| `method/` | Si la capacidad cita un paso del método, o es propia (`method/capacidades/<slug>.md`), leé la nota: puede que el proceso real haya cambiado y la skill no |

El destino de reglas de cada capacidad:

| Capacidad | Destino |
|---|---|
| `sacar-clips`, `armar-clips` (y la elección del panel) | `[clips]` |
| `generar-ig-reel`, `editar-reel-low`, `editar-reel-mid` | `[reels]` |
| `editar-yt-low`, `editar-yt-mid`, `armar-presentacion-yt`, `armar-presentacion-canvas`, `planificar-semana-youtube`, `publicar-yt-video`, `investigar-yt-tema`, `generar-yt-video` | `[youtube]` |
| `armar-carrusel` | `[carrusel]` |
| `escribir-email` | `[email]` |
| `crear-post-linkedin` | `[linkedin]` |
| Todas | `[todo]` |

**Si no hay evidencia, pará.** Decilo y no propongas nada: sin evidencia, cualquier cambio es una
opinión disfrazada de mejora. Si la persona tiene una queja pero ningún caso, pedile el próximo: que
la próxima vez que pase te lo diga sobre la pieza (queda registrado) o deje la nota al rechazar el
clip en el panel.

## Paso 2 — Encontrar el patrón

No alcanza con leer las quejas. Buscá qué tienen en común:

- **Los rechazados**: ¿fallan todos en el mismo lugar? ¿El mismo tipo de momento, el mismo largo,
  el mismo arranque?
- **Las notas y las correcciones**: son la señal más rica que hay, porque son exactamente la
  distancia entre lo que la capacidad produce y lo que se necesita.
- **Los momentos sacados antes de montar**: su `razon` dice qué criterio los dejó pasar.
- **Los pedidos**: si la persona le pide sistemáticamente algo que la skill no contempla, el problema
  es el alcance, no la redacción.
- **Los aprobados**: qué tenían de distinto. A veces la mejora es hacer explícito lo que en las
  corridas buenas pasó por casualidad.

Nombrá el patrón en una frase antes de tocar nada. Si no podés, todavía no hay patrón: decilo y
esperá más uso.

## Paso 3 — Proponer el cambio

Aplicá las reglas de forma de `.claude/skills/capacidad/references/estilo-skill.md`, pero **acotado
al patrón que encontraste**. Una capacidad que falla en un paso no necesita una reescritura entera.

El cambio es de una de dos clases, y se dice cuál:

- **Un diff al `SKILL.md`** (o a una de sus `references/`, como el `estilo.md` de una edición),
  cuando el patrón pide cambiar cómo trabaja la capacidad: un paso, un criterio, un valor por
  defecto.
- **Una o más reglas nuevas en `brand/reglas.md`**, cuando el patrón es una preferencia que tiene que
  valer siempre y se dice en una línea. Cada una con su destino adelante y de dónde sale:
  `- [clips] El título nunca arranca con un verbo en infinitivo. (de mejorar-capacidad, AAAA-MM-DD:
  3 clips rechazados con esa nota)`.

Mostrá:

1. **El patrón**, en una frase, con cuántas piezas lo respaldan.
2. **La evidencia**: dos o tres citas textuales (la nota de un rechazo, la corrección), con su pieza.
3. **El diff o las reglas propuestas**, acotados.
4. **Qué NO se cambia y por qué**, si hubo la tentación.

Si son pocas piezas (dos o tres), decilo: el cambio puede ser prematuro.

**Los criterios de los clips viven en `sacar-clips`.** El panel lee esa skill entera para elegir, así
que un cambio en sus criterios cambia lo que eligen los dos. Una regla `[clips]` también llega a los
dos.

## Paso 4 — Cerrar

La persona decide. Si aprueba, aplicá exactamente lo que aprobó, mostrá el diff final y ofrecé el
commit: `fix(skills): improve <slug> with feedback from N pieces` o, si es una regla,
`docs(brand): add rule for <destino>`. Si no aprueba, no se toca nada.

Con el cambio aplicado:

- Anotá en cada comentario que lo respaldó en qué quedó:
  `python tools/content/feedback.py actualizar <carpeta> <id> --regla "<la regla o el cambio, en una línea>"`.
  Así el próximo `anotar` muestra que ya es regla y no se vuelve a proponer.
- Si el estudio se usa también con Codex (existe `.agents/skills/`), corré
  `python tools/setup/codex.py`: la copia de la capacidad para Codex se pone al día con el cambio.

Si el patrón dice que el problema **no** es la skill —falta una conexión, el proceso de la persona
cambió, la capacidad está mal planteada de raíz— decilo. La respuesta correcta puede ser
`/agregar-conexion`, rehacerla con `/capacidad`, o dejar de usarla.

## Qué nunca hace

- **No edita el `SKILL.md` ni `brand/reglas.md` sin el sí de la persona** en esta conversación.
- **No inventa evidencia.** Si hay tres veredictos, son tres, y se dice que son pocos.
- **No baja una vara para que salgan más piezas.** Si la persona quiere otra vara, es su decisión, y
  queda escrita como regla o como cambio de la skill, con su porqué.
