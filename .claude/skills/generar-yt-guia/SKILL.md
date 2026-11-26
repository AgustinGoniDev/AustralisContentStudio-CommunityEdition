---
name: generar-yt-guia
description: "Trigger: armá la guía de este video, pasá este video a una guía práctica, convertí la transcripción en un método, necesito el recurso descargable de este video, guía o checklist a partir de un video, /generar-yt-guia. Transforma la transcripción de un video en una guía práctica o un método aplicable al mundo del público de la persona, y lo deja como borrador en workspace/guias/. No lo publica."
license: MIT
metadata:
  author: australis-ai
  version: "1.0"
---

# Generar una guía o un método a partir de un video

Transforma la transcripción de un video en una guía práctica o un método aplicable al mundo del
público de la persona: el recurso que después se entrega para sumar gente a la lista o se usa en un
email de nurturing.

Genera la guía, la valida con la persona, y la deja como borrador. **No la publica.**

## Con qué se arranca

La URL del video, su ID, o la ruta a una transcripción ya bajada. Si no llega nada, preguntá una sola
cosa: «¿de qué video querés la guía?» y esperá.

## Setup — Traer la transcripción y lo de la persona

1. **La transcripción**, si lo que llegó es un video y no un archivo:
   - un video público: `python tools/youtube-transcript/transcript.py "<URL o ID>" --lang <idioma del
     canal>,en` (la skill `youtube-transcript`); del JSON salen `text` y el idioma;
   - un video del canal propio que no es público: `node tools/youtube-channel-admin/fetch-transcript.js
     "<URL o ID>"` (la skill `obtener-transcript-canal-youtube`, que dice qué hacer con cada código de
     salida); del JSON salen `transcripcion`, `titulo`, `publicado` y `canal`.

   Si falla, reportá el error tal cual y pedí el ID correcto o la transcripción pegada.

2. **La rama del video**, outlier o servicio, en `method/producir-video-youtube.md` («Las dos ramas»
   y la forma del guion de cada una, paso 6). Si el video tiene pieza, la rama es su `slot`:

   ```bash
   python tools/content/records.py piezas listar --canal youtube
   ```

   Se busca la pieza por su `videoId` o su `url`. Si no la tiene, la rama se deduce de la
   transcripción y se le confirma a la persona en el paso 1. La rama orienta el formato de la guía; no
   lo decide.

3. **Lo de la persona:** `brand/avatar.md` (a quién le sirve la guía y en qué situación está),
   `brand/perfil.md` («Qué vendés», «Cuánto das»: si da el cómo completo o guarda una parte) y
   `brand/voz.md`. Con un archivo en `status: template`, decí en una línea cuál falta y seguí.

## Paso 1 — Analizar el contenido y proponer el formato

Leer la transcripción completa. Decidir cuál de los dos formatos encaja mejor. Manda lo que tiene la
transcripción; la rama es una pista:

| Formato | Cuándo | Suele salir de |
|---|---|---|
| Guía práctica | El video tiene pasos, un proceso, un «cómo hacer X» | La construcción de un outlier; lo construido en un video de servicio |
| Método o checklist | El video tiene conceptos, criterios, un «cómo evaluar X» | Las lecciones de un outlier o el diagnóstico de un video de servicio |

Mostrar:

```
**Rama del video:** [outlier | servicio] ([slot de la pieza | deducida de la transcripción])
**Formato propuesto:** [Guía práctica | Método o checklist]
**Razón:** [por qué esta transcripción encaja mejor con este formato]

**Título tentativo:** "[título]"

**Contenido principal en 3 puntos:**
- [idea 1]
- [idea 2]
- [idea 3]
```

Esperar aprobación o ajustes antes de seguir.

## Paso 2 — Generar la guía completa

Con el formato aprobado, escribir el contenido sobre el eje de lo que la persona vende
(`brand/perfil.md`, «Qué vendés») y el problema de su público (`brand/avatar.md`).

Reglas de transformación:

- Los casos y ejemplos del video se llevan al mundo del avatar: su situación, su rubro, su jerga
  («Cómo habla»).
- Los conceptos técnicos se traducen a impacto concreto: tiempo, errores, plata, tranquilidad.
- Siempre termina con algo accionable esta semana.
- La voz de `brand/voz.md`, sin buzzwords.
- Lo que da y lo que guarda, según «Cuánto das» de `brand/perfil.md`.

**Para una guía práctica:**

```
# [Título]

## El problema que esto resuelve
[Contexto del problema, en las palabras del público]

## Qué vas a aprender
- [punto 1]
- [punto 2]
- [punto 3]

## [Paso 1: ...]
[Contenido accionable con un ejemplo del mundo del avatar]

## [Paso 2: ...]
[Contenido accionable con un ejemplo específico]

## Cómo empezar hoy
[Un pedido concreto: qué hacer en los próximos 30 minutos]
```

**Para un método o checklist:**

```
# [Título del método]

## El problema que resuelve
[Contexto breve: por qué hace falta]

## El método: [Nombre]
[Descripción en 2 o 3 líneas]

## [Criterio o paso 1]
- [ ] [Acción concreta]
- [ ] [Señal a buscar]

## [Criterio o paso 2]
[Igual]

## Próximos pasos
[Un pedido específico: qué hacer con esto esta semana]
```

Mostrar la guía completa y pedir validación.

## Paso 3 — Validar y ajustar

La persona puede pedir cambios de redacción, estructura, ejemplos o cierre; aprobar directo; o pedir
el otro formato. Iterar hasta que esté aprobada.

## Paso 4 — Dejar el borrador

Guardar la guía aprobada en `workspace/guias/<AAAA-MM-DD>-<slug>/guia.md`, con la fecha de hoy y un
slug en kebab sin tildes salido del título. Al lado, un `guia.json` con el estado:

```json
{
  "tipo": "guia",
  "titulo": "…",
  "estado": "borrador",
  "creado_en": "AAAA-MM-DDTHH:MM:SS-03:00",
  "formato": "guia | metodo",
  "video_asociado": "<url del video>",
  "fuente": "<ruta de la transcripción>"
}
```

`creado_en` sale de
`python -c "import datetime as d; print(d.datetime.now().astimezone().isoformat(timespec='seconds'))"`.

Dónde se publica el recurso (una página, una carpeta compartida, la herramienta de email) lo decide la
persona: la guía queda como borrador y quien la publique la sube a mano.

## Paso 5 — Entregar

Mostrar el título, la ruta donde quedó y el formato elegido. Decir que está como borrador y que
publicarla es un paso de la persona. Si la guía se va a ofrecer como recurso en los videos, su link
puede ser uno de los destinos de `config.json` (`utm.destinations`), y así lleva UTM en cada
publicación.

## Qué nunca hace

- **No publica.** Deja el borrador.
- **No inventa casos de clientes.** Los ejemplos aplicados son genéricos o salen de un caso real de
  `brand/casos.md`, con su número.
- **No identifica al cliente de un video de servicio.** La guía sale del video y pasa la
  misma búsqueda de lo prohibido (paso 7 de `method/producir-video-youtube.md`): sin nombre, empresa
  ni dato que lo identifique, salvo lo que cubra su permiso registrado.
- **No sigue sin la aprobación del formato.** El paso 1 tiene una espera a propósito.
