# Cómo se escribe una skill

Reglas de forma para las skills que genera `capacidad` y para los cambios que propone
`mejorar-capacidad`.

## El frontmatter

```yaml
---
name: <slug>
description: "Trigger: <las palabras que usa la persona>, /<slug>. <Qué hace>. NO es <la parecida>."
license: MIT
metadata:
  version: "1.0"
---
```

`name`: igual al nombre de la carpeta. Minúsculas, guiones, sin tildes ni eñes.

`description`: es lo único que Claude Code lee para decidir si esta skill aplica. Va en una línea,
entre comillas, y arranca por los disparadores, seguidos de lo que hace. **Los disparadores son las
palabras textuales de la persona**: si dice «armemos el guion del short», ese es el disparador, no
«generar contenido de video». Si hay otra capacidad parecida, la descripción dice cuál no es: así
Claude no elige la equivocada.

Malo: `description: Ayuda con guiones.`
Bueno: `description: "Trigger: armemos el guion del short, guion para el short de mañana, /guion-short. Escribe el guion de un short a partir de una idea de brand/perfil.md, con tres ganchos y el texto en pantalla. NO es el guion de un reel (generar-ig-reel)."`

## El cuerpo

**Corto.** Una skill larga se sigue peor que una corta: apuntá a menos de una pantalla y media.

**Apunta, no repite.** El proceso está en la nota de `method/capacidades/`. La skill dice qué hacer
y dónde mirar, no vuelve a contar todo. Si algo cambia, se cambia en un solo lugar.

**Instrucciones, no explicaciones.** Quien lee esto necesita saber qué hacer. El porqué vive en la
nota del proceso.

**Rutas del estudio.** Lo de la persona se lee de `brand/`; el método, de `method/`; lo que se
produce va a `workspace/`; los motores están en `tools/`. Una skill no nombra rutas fuera del
repositorio ni herramientas que la persona no usa.

Estructura:

```markdown
# <Título>

## Antes de empezar
Qué leer: la nota del proceso, los ejemplos y, si tiene destino, las reglas.

## Pasos
Numerados. Uno por acción.

## Dónde se decide
La tabla de decisión.

## Antes de entregar
La lista de control contra la vara de calidad.

## Nunca
Los anti-patrones.
```

## Referencias a los ejemplos

Los ejemplos no se copian dentro de la skill. Se referencian:

```markdown
## Antes de empezar

Leé el proceso completo en `method/capacidades/<slug>.md`.
Mirá los ejemplos en `method/capacidades/<slug>/ejemplos/`: el marcado como mejor muestra a qué
apuntar; el contraejemplo, qué evitar.
```

Así, cuando la persona ajusta su proceso, la skill sigue siendo válida.

## El idioma

Todo en español: descripción, pasos, tablas, con voseo cuando se le habla a la persona. Los nombres
de archivo y carpeta, sin tildes; las claves del frontmatter, en inglés.

## Lo que no va

- Nada que la persona no haya dicho.
- Pasos genéricos de relleno («analizá el contexto», «considerá al público»). Si no salió de la
  entrevista, no va.
- Explicaciones de por qué el proceso es así. Eso está en la nota.
- Referencias a herramientas que la persona no usa.
- Publicar o mandar algo sin su sí.

## Antes de darla por hecha

- El frontmatter tiene `name` y `description`, y la descripción trae los disparadores reales.
- El cuerpo entra en pantalla y media.
- Cada paso salió de algo que la persona dijo.
- Los ejemplos están referenciados, no copiados.
- La tabla de decisión tiene al menos una fila. Si no tiene ninguna, esto es una plantilla y no una
  capacidad: volvé al paso 2 de `capacidad`.
