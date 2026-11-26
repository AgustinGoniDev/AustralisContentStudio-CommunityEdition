---
name: escribir-email
description: "Trigger: escribí el mail del video, mail de este video, email para este video de YouTube, escribí el email de esta semana, un tema para mandar por mail, escribí un email de nurturing, mail para la lista, mail para apretar, email de conversión, escribí un email, /escribir-email. Escribe los emails de la lista de la persona —el de un video nuevo, uno de nurturing o uno de conversión— con method/email.md y su voz, lo deja en borrador con su HTML y su estado en workspace/emails/, y entrega 3 o 4 opciones de asunto. No manda nada: el envío lo hace la persona desde su herramienta de email (GoHighLevel u otra). NO usar para un post de LinkedIn ni para una propuesta comercial."
license: MIT
metadata:
  author: australis-ai
  version: "1.0"
---

# Escribir un email

Escribís los emails que van a la lista de la persona. El de partida es el de cada video nuevo, el
modo `video`. Aparte, y solo si la persona los pide, uno que nutre a quien se sumó a la lista
(`nurturing`) o uno que empuja a abrir una conversación (`apretar`). Cada envío gasta atención de la
lista; por eso antes de escribir se decide si vale.

Lo que ya existe no se repite acá:

- **La doctrina de email** (formato, voz, asunto, pedido, firma y checklist): `method/email.md`.
  Leela entera antes de escribir y aplicala sin excepción.
- **El procedimiento del email de un video**: `method/compartir-video-por-email.md`. Manda en el modo
  `video`.
- **Lo de la persona:** `brand/voz.md` (la voz y su ajuste para el email), `brand/perfil.md` (las
  ideas, «Qué vendés», «Nunca» y con qué nombre firma), `brand/avatar.md` (a quién le escribe, sus
  objeciones), `brand/canales.md` (si el email es un canal, con qué herramienta sale y a dónde lleva a
  la gente) y las reglas `[email]` y `[todo]` de `brand/reglas.md`. Si una regla choca con esta skill,
  gana la regla.
- **El método** (por qué funciona un asunto, las dos listas, cómo se valida un ángulo):
  `references/referencia-email.md`. **Lo medido en la lista propia**:
  `references/patrones-ganadores.md`. Leelo antes de escribir; si está vacío, no hay patrones propios
  todavía y no se toman los de nadie más.
- **El molde HTML y la forma de los archivos** están en esta skill («Los archivos» y «El HTML»). Es el
  único molde de email del sistema.

Con un archivo de `brand/` en `status: template`, decí en una línea cuál falta y que se completa con
`/arranque`, y seguí con lo que haya. Sin `brand/voz.md`, el email sale con un registro neutro y se
avisa.

## Con qué se arranca

Un video de YouTube (link), un caso, un dolor con nombre o un tema para mandar por mail, y el modo si
la persona lo dice. Si no dice el modo, se deduce de la tabla. Si no viene nada, se pregunta.

«El email de esta semana» es el modo `video` con el último video publicado. Si no viene el link, se
pregunta cuál es el video.

## Paso 0 — ¿Vale este envío?

Antes de escribir una línea, respondé por escrito estas cuatro preguntas:

1. **¿Qué gana el negocio de la persona con este envío?** Mueve a alguien hacia una conversación,
   nutre con un ángulo nuevo o entrega algo prometido. Si la respuesta es «mantener presencia» o
   «porque toca», no se escribe el mail y se le dice a la persona por qué.
2. **¿Hay sustancia verificada?** La transcripción del video, un caso con su número en
   `brand/casos.md`, un dolor dicho en una conversación (`workspace/conversaciones/`). Sin sustancia
   no hay mail.
3. **¿A quién va?** A la lista, con una regla: un mail por persona por día. Quien ese día recibe otro
   mail (de una secuencia, por ejemplo) no recibe este. Los que ya son clientes no deberían recibir
   nurturing ni conversión; si el mail no le sirve a toda la lista, se dice y la persona decide la
   segmentación en su herramienta.
4. **¿Ya hay un mail de este ángulo?** Buscá en `workspace/emails/*/email.json`. Si el ángulo ya se
   usó, se cuenta desde otro enfoque o se reusa el que funcionó.

El filtro es el envío, no la escritura: una vez decidido que va, se escribe y se entrega, sin pulir
de más.

## Qué modo corresponde

| Lo que hay | Modo | Fase | Qué hace el mail | Pedido |
|---|---|---|---|---|
| Un video propio publicado (también «el email de esta semana») | `video` | según el video | Enseña la idea central del video (quien no lo ve se la lleva igual) y manda a verlo | El link al video |
| Un dolor de fondo o un caso verificado, para quien se sumó a la lista | `nurturing` | `nutricion` | Enseña una cosa. Trabaja el problema de fondo de `brand/avatar.md` | Un video o un recurso de la persona |
| Una objeción o un caso con resultado verificado, para alguien ya nutrido | `apretar` | `conversion` | Empuja a abrir una conversación sin oler a venta: la trampa, el reencuadre de valor, el caso al final | Abrir una conversación por el canal que dé la persona; el link no se inventa |

Arcos, en una línea cada uno:

- `video`: gancho que contradice una creencia → la idea del video → el dato que la prueba → una
  frase que presenta el video → pedido → firma. Si `method/compartir-video-por-email.md` fija otro
  orden, manda el método.
- `nurturing`: escena reconocible del avatar → la idea → el caso o el dato → pedido → firma. Se
  sostiene solo: puede llegar en cualquier orden y a cualquier persona nueva.
- `apretar`: el problema o la trampa → el reencuadre en valor (horas, errores, control; nunca plata)
  → autoridad breve desde trabajos reales → el caso verificado al final → pedido → firma. Sin precio:
  el precio se habla en la conversación. Las objeciones salen de «Por qué todavía no te compra» de
  `brand/avatar.md`.

## Pasos

1. **Leé** `method/email.md` y, en el modo `video`, `method/compartir-video-por-email.md`; además
   `brand/voz.md` y `references/patrones-ganadores.md`. Si `brand/canales.md` dice que el email no es
   uno de los canales de la persona, decilo antes de seguir.
2. **Respondé el Paso 0** y elegí el modo. Mostrale a la persona en 3 o 4 líneas: modo, ángulo, a
   quién va, qué gana el negocio, la fase y a qué idea de `brand/perfil.md` responde. Esperá el sí
   antes de escribir.
3. **Juntá la sustancia.**
   - `video`: la transcripción, con la skill `youtube-transcript` (o `obtener-transcript-canal-youtube`
     si el video no es público), o la que ya esté en `workspace/transcripts/`. El título, del oEmbed,
     no de memoria:
     `curl -s "https://www.youtube.com/oembed?url=https://www.youtube.com/watch?v=<ID>&format=json"`.
   - `nurturing` y `apretar`: el caso o el dolor con su archivo (`brand/casos.md`,
     `workspace/conversaciones/`). Un número que no está escrito en una fuente no se usa.
   - Lo que falte (el link del pedido, la fecha de envío, el video asociado y la herramienta con que
     sale), en una sola pregunta. Sin respuesta, queda `pendiente` en el `email.json` y el HTML no se
     entrega como listo.
4. **Escribí el cuerpo** con el formato y la voz de `method/email.md`, el arco del modo y las reglas
   duras de abajo.
5. **Escribí 3 o 4 asuntos.** Regla del método: la frase más fuerte del cuerpo va al asunto. Releé el
   cuerpo; si el gancho quedó enterrado en un párrafo, subilo. Largo y forma, los de
   `method/email.md`. Sumá un preheader de una línea (lo que se ve en la bandeja al lado del asunto)
   que no hable del mail en sí.
6. **Mostrá el asunto recomendado, las alternativas, el preheader y el cuerpo, y pedí aprobación.**
   Iterá hasta el sí. Un borrador sin aprobar no se guarda.
7. **Guardá** los tres archivos (ver «Los archivos» y «El HTML»).
8. **Corré los greps** de «Antes de entregar» sobre el HTML y corregí.

## Los archivos

El borrador aprobado vive en `workspace/`:

```
workspace/emails/<AAAA-MM-DD>-<slug>/email.md     el borrador aprobado, en texto
workspace/emails/<AAAA-MM-DD>-<slug>/email.json   los datos del envío
workspace/emails/<AAAA-MM-DD>-<slug>/email.html   el HTML que se pega en la herramienta de email
```

La fecha es la de hoy. El `slug` sale del asunto elegido en kebab-case, sin tildes, máximo cuatro
palabras.

`email.md` lleva la línea `ASUNTO:`, la línea `PREHEADER:` y el cuerpo aprobado con la firma.

`email.json` lleva siempre todas estas claves; la que no aplica va en `null` (o `[]` si es lista):

```json
{
  "tipo": "email",
  "modo": "video | nurturing | apretar",
  "titulo": "el asunto elegido",
  "estado": "borrador",
  "creado_en": "AAAA-MM-DDTHH:MM:SS-03:00",
  "asunto": "el asunto elegido",
  "asuntos_alternativos": ["las opciones que no se eligieron"],
  "preheader": "...",
  "cuerpo": "el texto aprobado, sin HTML, con la firma",
  "cta": "qué pide el pedido",
  "cta_url": "el link, o \"pendiente\", o null si el pedido es una respuesta",
  "fase": "atraccion | nutricion | conversion | conexion",
  "idea": 1,
  "segmento": "a quién va: la lista, con la segmentación que decida la persona",
  "que_gana": "qué gana el negocio con el envío, en una línea",
  "fuente": ["rutas o links de donde salió la sustancia"],
  "dia_envio": "AAAA-MM-DD, o \"pendiente\"",
  "video_asociado": "URL, o null",
  "canal_envio": "la herramienta con que sale (de brand/canales.md), o \"pendiente\""
}
```

- `creado_en` sale de
  `python -c "import datetime as d; print(d.datetime.now().astimezone().isoformat(timespec='seconds'))"`.
- `idea` es el número de la idea de `brand/perfil.md`.
- `segmento`, `que_gana` y `fuente`: lo que salió del Paso 0 y del paso 3.
- Un link a un recurso o a la web de la persona lleva UTM y sale del generador local:
  `python tools/utm/utm.py link <url> --campaign <slug del email> --source email --medium email`. El
  link al video va tal cual, `https://www.youtube.com/watch?v=<ID>`.

## El HTML

El HTML va junto al borrador, como `email.html` en la misma carpeta. Es lo que la persona pega en su
herramienta de email (`brand/canales.md`, «Herramientas») y lo que revisa antes de mandar.

Estructura obligatoria. Los valores entre llaves salen de la marca:

- `{marca}`: `name` de `brand/brand.json`; si está vacío, el nombre con que firma la persona.
- `{encabezado}`: si `logo` de `brand/brand.json` es un link público (`https://…`), un
  `<img src="{logo}" alt="{marca}" height="32" style="display:block;height:32px;width:auto;">`; si
  no, el texto `{marca}` en negrita, 16px. Un logo que es un archivo local no sirve en un email: no se
  adjunta.
- `{color_link}`: `colors.accent_deep` de `brand/brand.json`, si se lee bien sobre blanco; si no,
  `colors.ink`.
- `{firma}`: el nombre con que firma la persona (`method/email.md`, «La firma»).

```html
<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>[asunto del email]</title>
</head>
<body style="margin:0;padding:0;background-color:#f5f5f5;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Helvetica,Arial,sans-serif;">

  <div style="display:none;max-height:0;overflow:hidden;opacity:0;">[preheader]</div>

  <table width="100%" cellpadding="0" cellspacing="0" style="background-color:#f5f5f5;padding:32px 16px;">
    <tr>
      <td align="center">
        <table width="100%" cellpadding="0" cellspacing="0" style="max-width:560px;background-color:#ffffff;border-radius:4px;overflow:hidden;">

          <!-- Header -->
          <tr>
            <td align="center" style="padding:24px 40px;border-bottom:1px solid #eeeeee;">
              {encabezado}
            </td>
          </tr>

          <!-- Body -->
          <tr>
            <td style="padding:32px 40px;font-size:15px;line-height:1.75;color:#1a1a1a;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Helvetica,Arial,sans-serif;">
              [párrafos del email: cada párrafo en su propio <p style="margin:0 0 16px 0;">]
              [negritas en conceptos clave con <strong>]
              [el pedido como <a href="..." style="color:{color_link};text-decoration:none;font-weight:bold;">→ Texto del pedido</a>]
              <p style="margin:24px 0 0 0;">— {firma}</p>
            </td>
          </tr>

          <!-- Footer -->
          <tr>
            <td align="center" style="padding:16px 40px;border-top:1px solid #eeeeee;font-size:12px;color:#888888;">
              {marca}
            </td>
          </tr>

        </table>
      </td>
    </tr>
  </table>

</body>
</html>
```

**Párrafos** (legibilidad en la bandeja): cada idea va en su propio `<p>`, separado del siguiente.
Nada de párrafos de cinco líneas o más ni de bloques de texto corridos. El gancho, cada paso del
desarrollo y el pedido son párrafos distintos. Se respetan los saltos del borrador aprobado: un salto
de línea doble en el borrador es un `<p>` nuevo en el HTML.

**Negritas** (`<strong>`): conceptos clave, datos concretos (números, tiempos, herramientas) y la idea
central de cada párrafo. Sin abusar: dos o tres por párrafo como máximo.

**Sin imágenes en el cuerpo** (`method/email.md`, formato): la única imagen, si la hay, es el logo del
encabezado. Si hay algo que mostrar, va como link.

**Link de baja:** lo agrega la herramienta de email con su pie automático. El HTML no lleva ninguna
etiqueta de baja, que cambia de una herramienta a otra.

## Reglas duras

- **No se inventa nada.** Ningún caso, número, cliente ni cita que no esté en `brand/`, en una
  conversación o en la transcripción. Sin fuente, se pregunta o se omite.
- **Ninguna promesa de plata.** Ni «facturá más», ni «10x», ni ingresos de nadie. El número grande es
  valor para el cliente (horas, errores, control) y solo si está medido. Sin precios. Lo que diga
  «Nunca» de `brand/perfil.md` también vale.
- **Sin urgencia falsa.** Una fecha límite o un cupo van solo si existen y la persona los confirma.
- **Cada mail se sostiene solo.** Nada de «como te conté ayer» ni «mañana te mando».
- **Un solo pedido**, que manda a un lugar donde el resultado se ve. En `apretar` el pedido es siempre
  un link.
- **Sin imágenes en el cuerpo**, tampoco en `apretar`. Mostrar algo de un cliente necesita su permiso,
  se muestre donde se muestre.
- **Sin marcas de texto generado.** Ninguna raya (—) dentro de una oración: la única es la de la
  firma; en su lugar, coma, punto y coma, punto y aparte, o se reformula. Sin muletillas de relleno
  («en un mundo cada vez más...», «la realidad es que...») ni conclusiones que resumen («En
  definitiva...», «Al final del día...»). La muletilla prohibida es «no se trata de X sino de Y»; un
  contraste corto como «No es una herramienta. Son archivos.» está permitido. Sin listas de tres
  balanceadas por costumbre.

## Antes de entregar

```bash
F=workspace/emails/<AAAA-MM-DD>-<slug>/email.html
grep -n '—' "$F"                                                   # solo la firma
grep -noE '\{\{[^}]*\}\}' "$F"                                     # VACÍO: tampoco va la etiqueta de baja
grep -noE '\{(marca|encabezado|color_link|firma)\}' "$F"           # VACÍO: se reemplazaron los valores de la marca
grep -o '<img' "$F" | wc -l                                        # 0 o 1: solo el logo del encabezado
grep -nioE 'factur|10x|garantizad|ingresos' "$F"                  # VACÍO
grep -nioE 'transformaci[oó]n digital|potenci|ecosistema|sinergia|en definitiva|al final del d[ií]a|no se trata de' "$F"   # VACÍO
grep -nioE 'agend[aá][a-z]*( una)? llamada|complet[aá] el formulario|seguime en redes' "$F"   # VACÍO, salvo que el pedido sea ese
grep -nioE '>\s*hola' "$F"                                         # VACÍO
grep -o '<a href' "$F" | wc -l                                     # 1: el pedido (la baja la agrega la herramienta)
sed -n '/<!-- Body -->/,/<!-- Footer -->/p' "$F" | sed 's/<[^>]*>//g' | wc -w   # dentro del largo de method/email.md
```

En un email en español, además, las palabras que suelen perder la tilde (revisar a mano):

```bash
grep -nwE 'dia|dias|mas|tambien|despues|asi|aca|numero|tenes|queres|podes|sabes' "$F"
```

Después, releé contra el checklist de `method/email.md`: una idea, el asunto cumple lo que promete, un
pedido, el gancho sin saludo, el largo, sin palabras prohibidas ni conclusiones genéricas. Y una más:
¿la frase más fuerte está en el asunto?

## Cómo se entrega

La ruta de la carpeta, el asunto recomendado con sus alternativas, el preheader, y qué gana el negocio
con este envío en una línea. A la vista, lo que quedó `pendiente`.

El envío lo hace la persona, desde su herramienta de email, y nada sale sin su aprobación:

1. Crea una campaña (o un envío) y pega `email.html` en su editor.
2. Carga el asunto y el preheader.
3. Se manda una prueba a su propia casilla y la revisa ahí.
4. Con el visto bueno, la manda a la lista, con la segmentación que decida.

No abras el archivo: la persona decide cuándo lo mira.

## Qué no hace

- **No manda nada** ni programa campañas.
- **No escribe la bienvenida automática** de la lista: la manda la herramienta de la persona.
- **No escribe en `brand/`** ni en `patrones-ganadores.md` por su cuenta: lo medido se carga cuando
  una persona mira las métricas en su herramienta (ver ese archivo).
- **No escribe secuencias**: los mails `nurturing` son candidatos a una secuencia cuando la persona la
  arme (`references/referencia-email.md`, §7).
- **No hace lanzamientos.** Un lanzamiento va atado a una oferta con precio y ventana, que el método
  no supone.
