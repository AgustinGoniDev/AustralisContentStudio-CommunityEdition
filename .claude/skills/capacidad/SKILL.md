---
name: capacidad
description: "Trigger: quiero que el estudio haga X, enseñale a hacer esto, armemos otra capacidad, quiero una skill para X, siempre hago X a mano, /capacidad. Baja a un documento el proceso real de la persona —el último caso, sus decisiones, sus ejemplos buenos y malos— y genera con eso una capacidad nueva hecha a su medida: la nota del proceso en method/capacidades/ y la skill en .claude/skills/. NO es para arreglar una capacidad que ya existe (mejorar-capacidad) ni para conectar un servicio externo (agregar-conexion)."
license: MIT
metadata:
  author: australis-ai
  version: "1.0"
---

# Bajar el proceso y construir la capacidad

## La idea

La skill de otro no sirve. Lo que hace útil a una herramienta es que codifique **cómo trabaja esta
persona**: qué mira, en base a qué decide, qué considera un buen resultado.

Eso no se saca preguntando «¿cómo hacés X?». A esa pregunta cualquiera contesta una versión
idealizada y ordenada de su proceso, que no es el proceso.

Se saca reconstruyendo **el último caso real**.

## Antes de empezar

1. **Que no exista ya.** Mirá la tabla «Te piden… → capacidad» de `CLAUDE.md` y `.claude/skills/`.
   Si existe y no anda como quiere, es `/mejorar-capacidad`. Si lo que falta es acceso a un servicio
   (una API, una plataforma), es `/agregar-conexion`.
2. **Dos o tres ejemplos reales** que la persona considere buenos: guiones, posts, piezas que ya
   hizo. Sin material propio, lo que sale es una plantilla con otro nombre: si no los tiene a mano,
   pará y que los busque.
3. Leé `brand/perfil.md`, `brand/voz.md` y `brand/avatar.md` si la capacidad escribe por ella. Si
   están en `status: template`, se sigue igual y se dice en una línea.

Una pregunta por vez durante toda la entrevista.

---

## Paso 1 — El último caso

> Contame el último `<X>` que hiciste. Desde qué te lo disparó hasta que lo diste por cerrado.

Dejala contar sin interrumpir. Después reconstruí la línea de tiempo paso a paso.

Por cada paso, tres cosas:

| Qué preguntás | Para qué sirve |
|---|---|
| ¿Qué miraste? | Los **insumos**, con nombre concreto: qué archivo, qué grabación, qué dato |
| ¿Qué decidiste ahí? | Los puntos donde hay criterio |
| ¿Qué produjiste? | El resultado parcial de ese paso |

**Los insumos con nombre son lo que después hace que la skill sepa dónde buscar.** «Miro lo que
grabé» no sirve; «abro la transcripción del video en `workspace/transcripts/` y busco la frase que
más repetí» sí.

## Paso 2 — Los puntos de decisión

> ¿En qué momento tuviste que elegir entre dos caminos? ¿En base a qué elegiste?

Estos son los que convierten un proceso en una capacidad. Un proceso sin puntos de decisión es una
plantilla: se rellena y listo.

Por cada uno, anotá la condición y el criterio. Van a ser la tabla de decisión de la skill.

Si dice que no hay decisiones, insistí una vez con un ejemplo: *«cuando el video es más corto,
¿hacés lo mismo?»*. Casi siempre aparece algo.

## Paso 3 — Los ejemplos buenos

Pedile los dos o tres resultados reales y copialos a `method/capacidades/<slug>/ejemplos/`. Si un
ejemplo trae datos que no pueden versionarse (nombres de clientes, números privados), anonimizalo
con ella o guardalo en `workspace/capacidades/<slug>/ejemplos/`, que no viaja con el repositorio, y
la nota dice dónde está.

Después, las dos preguntas que valen oro:

> De estos, ¿cuál te parece el mejor? ¿Por qué ese y no el otro?

> ¿Tenés alguno que haya salido mal, o que hoy no publicarías?

**El contraste entre el bueno y el malo es la vara de calidad.** Es la única forma confiable de que
enuncie un criterio que tiene implícito y nunca escribió. Si le preguntás directamente «¿qué hace
que esto esté bien?», contesta generalidades; comparando dos cosas suyas, lo dice sin darse cuenta.

Guardá el malo también, marcado como contraejemplo.

## Paso 4 — Lo que no se hace

> ¿Qué hace que un `<X>` te dé vergüenza publicarlo?

Las respuestas van a la sección «Nunca» de la skill. Suelen ser más precisas que los criterios
positivos.

## Paso 5 — La pregunta de cierre

Leele el proceso reconstruido, completo. Después:

> ¿Esto es lo que hacés, o es lo que te gustaría hacer?

Casi siempre corrige algo. **Esa corrección es el proceso real**: es donde se cae la versión
idealizada y aparece lo que de verdad pasa.

No sigas sin hacer esta pregunta.

---

## Paso 6 — Escribir los dos artefactos

Dos archivos, con vidas distintas a propósito.

### La nota del proceso, el activo

`method/capacidades/<slug>.md`. Sigue esta forma:

```markdown
---
status: complete
updated: AAAA-MM-DD
---

# <Cómo lo llama la persona>

Una línea: qué es esto y cuándo se hace.

## Cuándo arranca
El disparador concreto.

## Con qué se arranca
Los insumos, con nombre y ruta.

## Los pasos
1. ...

## Dónde se decide
| Si pasa esto | Entonces | Porque |
|---|---|---|

## Qué es un buen resultado
La vara, salida del contraste entre ejemplos.

## Nunca
Los anti-patrones.

## Ejemplos
- [Uno](<slug>/ejemplos/1.md): el mejor, según la persona, porque...
- [Otro](<slug>/ejemplos/2.md)
- [Contraejemplo](<slug>/ejemplos/mal-1.md): qué le falla
```

Esta nota **sobrevive a cualquier herramienta**. Se lee sin Claude, es de la persona, y si mañana
cambia el formato de las skills se regenera todo desde acá.

### La skill, lo ejecutable

`.claude/skills/<slug>/SKILL.md`. Corta, y **apunta** a la nota en vez de repetirla.

Seguí `references/estilo-skill.md` para la forma, y `assets/plantilla-skill.md` como esqueleto.

**Los disparadores salen del vocabulario de la persona.** Si dice «armar el guion del short», la
skill se dispara con «armar el guion del short», no con «generar contenido». Es concreto, y es la
mitad de por qué la herramienta le va a resultar propia.

Si la capacidad deja archivos, van en una carpeta de `workspace/` con nombre propio
(`workspace/<carpeta>/<AAAA-MM-DD>-<tema>/`), como las demás.

## Paso 7 — Registrar

- Sumá una fila a la tabla «Te piden… → capacidad» de `CLAUDE.md`, con las palabras de la persona.
- Si la capacidad necesita un destino propio de reglas (`[guiones]`, por ejemplo), sumalo a la lista
  de destinos de `brand/reglas.md` y que la skill lea esas líneas y las `[todo]`.
- Claude Code registra las skills al arrancar: la nueva se dispara desde la próxima sesión.
- Si el estudio se usa con Codex (existe `.agents/skills/`), corré `python tools/setup/codex.py`:
  copia la skill nueva donde la busca Codex. La skill se escribe siempre en `.claude/skills/`.
- Ofrecé el commit: `git add method/capacidades .claude/skills/<slug> CLAUDE.md` y
  `feat(skills): add <slug>`. Es su repositorio; si no quiere, no.

---

## Reglas

- Sin ejemplos reales no se construye. No hay excepción.
- Nunca escribas un paso que la persona no describió.
- La skill apunta a la nota; no la duplica. Una sola fuente de verdad.
- Los disparadores usan sus palabras, no las tuyas.
- La pregunta de cierre no se saltea.
- Una capacidad por vez.
