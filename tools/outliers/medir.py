# -*- coding: utf-8 -*-
"""Mide contra su canal videos sueltos (los que marcó Radar, o cualquier link) con la misma cuenta y la misma vara de
outliers.py, y junta corridas en un solo archivo para el informe.

    python medir.py medir <link o id> [<link o id> ...] [--salida radar.json] [--mi-canal @canal] [--tope 250]
        mide cada video contra los videos largos de su canal. Lo que no se puede medir queda en `no_medidos` con el
        motivo, sin número. Lo que no llega a la vara se mide igual y dice qué piso no cumple (`no_pasa`).
    python medir.py juntar <archivo.json> [<archivo.json> ...] [--salida resultados.json]
        junta lo que dejaron `outliers.py buscar` (un archivo por tema) y `medir`, sin repetir videos, en un archivo
        que `outliers.py informe` lee tal cual, e imprime una línea por video.

Un id suelto que empieza con guion va después de `--` (`medir.py medir -- -abc123def45`); un link entero, no.

La cuenta (el múltiplo ajustado por edad contra la mediana de los 15 largos más cercanos), la vara, el título real y el
idioma salen de outliers.py, que está al lado y no se modifica: hay una sola fórmula. Este archivo agrega solo cómo se
llega a un video suelto (su canal sale de la página del video) y cómo se juntan las corridas.
"""
import argparse
import datetime
import json
import os
import re
import sys
import time
import urllib.parse

# Con `python -I` el directorio del script no entra en sys.path: se agrega a mano para encontrar outliers.py.
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import outliers as O  # noqa: E402

# El idioma que detecta outliers.py, por nombre, y su código: el de PAISES y el de workspace/inventario.json.
CODIGO = {"español": "es", "portugués": "pt", "inglés": "en", "hindi": "hi", "ruso": "ru", "chino": "zh-Hans",
          "japonés": "ja", "coreano": "ko", "alemán": "de", "francés": "fr", "turco": "tr", "indonesio": "id",
          "árabe": "ar", "italiano": "it", "vietnamita": "vi"}
if set(CODIGO.values()) != set(O.PAISES):
    sys.exit("medir.py: los idiomas de outliers.py cambiaron. Actualizá CODIGO en medir.py antes de seguir.")

_ID = re.compile(r"[A-Za-z0-9_-]{11}")


# ─────────────────────────── un video suelto ───────────────────────────

def video_id(entrada):
    """El id de 11 caracteres de un link de YouTube (watch, youtu.be, shorts, live, embed) o de un id suelto."""
    t = (entrada or "").strip()
    if _ID.fullmatch(t):
        return t
    u = urllib.parse.urlparse(t if "://" in t else "https://" + t)
    host = u.netloc.lower().split(":")[0]
    cand = ""
    if host == "youtu.be" or host.endswith(".youtu.be"):
        cand = u.path.strip("/").split("/")[0]
    elif host == "youtube.com" or host.endswith(".youtube.com"):
        cand = (urllib.parse.parse_qs(u.query).get("v") or [""])[0]
        if not cand:
            m = re.match(r"/(?:shorts|live|embed|v)/([^/?#]+)", u.path)
            cand = m.group(1) if m else ""
    return cand if _ID.fullmatch(cand) else None


def _reproductor(pagina):
    """El bloque `ytInitialPlayerResponse` de la página de un video, o None."""
    m = re.search(r"ytInitialPlayerResponse\s*=\s*\{", pagina or "")
    if not m:
        return None
    try:
        return json.JSONDecoder().raw_decode(pagina, m.end() - 1)[0]
    except ValueError:
        return None


def _entero(x):
    return int(x) if str(x or "").isdigit() else 0


def del_video(vid):
    """Lo que dice la página del video: el canal, las vistas exactas, la duración y la fecha. None si no vino."""
    pagina = O.traer(f"https://www.youtube.com/watch?v={vid}&hl=en&gl=US", 40)
    r = _reproductor(pagina)
    if r is None:
        canal = re.search(r'"channelId":"(UC[\w-]{22})"', pagina or "")
        return {"canal_id": canal.group(1)} if canal else None
    det = r.get("videoDetails") or {}
    micro = (r.get("microformat") or {}).get("playerMicroformatRenderer") or {}
    fecha = (micro.get("publishDate") or micro.get("uploadDate") or "")[:10]
    return {"canal_id": det.get("channelId") or micro.get("externalChannelId") or "",
            "canal": det.get("author") or micro.get("ownerChannelName") or "",
            "titulo": det.get("title") or "",
            "vistas": _entero(det.get("viewCount")),
            "dur_s": _entero(det.get("lengthSeconds")),
            "publicado": fecha if re.fullmatch(r"\d{4}-\d{2}-\d{2}", fecha) else "",
            "vivo": bool(det.get("isLiveContent") or det.get("isUpcoming"))}


def canal_por_oembed(info):
    """Si la página del video no trajo el canal: el autor del oEmbed (`@usuario` o `/channel/UC…`)."""
    m = re.search(r"youtube\.com/(@[^/?#]+|channel/(UC[\w-]{22}))", (info or {}).get("author_url") or "")
    if not m:
        return ""
    if m.group(2):
        return m.group(2)
    canal_id, _titulos = O.mi_canal(m.group(1))   # la misma página «Videos» que outliers.py lee para tu canal
    return canal_id


def motivo(vid, largos, pag):
    """Por qué `outliers.medir` no pudo medir el video. Diagnostica; la cuenta es la de outliers.py."""
    if not largos:
        return ("la pestaña «Videos» del canal vino sin videos largos: puede ser el límite de pedidos de YouTube, o "
                "un canal sin videos de más de 3 minutos")
    if not any(x["id"] == vid for x in largos):
        if pag.get("vivo"):
            return "es un vivo, o lo fue: no está en la pestaña «Videos» del canal y no hay con qué compararlo"
        if 0 < pag.get("dur_s", 0) <= 180:
            return "dura 3 minutos o menos, o es un Short: la cuenta compara solo videos largos"
        return (f"no está entre los {len(largos)} videos largos más recientes del canal (la primera página de su "
                "pestaña «Videos»): es más viejo y no hay con qué compararlo")
    if len([x for x in largos if x["id"] != vid]) < 4:
        return "el canal tiene menos de 5 videos largos en su primera página: no alcanza para comparar"
    return "la mediana del canal da cero: no hay con qué comparar"


def no_pasa(v, mio_id=""):
    """Los pisos de la vara de outliers.py que el video no cumple. Vacío: pasa todos."""
    out = []
    if v["vistas"] < O.MIN_VISTAS:
        out.append(f"menos de {O._miles(O.MIN_VISTAS)} vistas")
    if v["dur_s"] < O.MIN_SEG:
        out.append(f"menos de {O.MIN_SEG // 60} minutos")
    if v["mediana_canal"] < O.MIN_MEDIANA:
        out.append(f"canal con mediana de menos de {O._miles(O.MIN_MEDIANA)} vistas")
    if v["multiplo"] < O.MULT_MIN:
        out.append(f"menos de {O.MULT_MIN:g}x su canal")
    if v["multiplo"] > O.MULT_MAX:
        out.append(f"más de {O.MULT_MAX:g}x su canal")
    if mio_id and v["canal_id"] == mio_id:
        out.append("es de tu canal")
    return out


def medir_links(entradas, salida, mi="", tope=250):
    mio_id, mios = O.mi_canal(mi) if mi else ("", [])
    if mi and not mio_id:
        print(f"⚠ no encontré el canal {mi}: no se compara contra tus videos", flush=True)
    medidos, no_medidos, canales, vistos, vacios = [], [], {}, set(), 0
    for entrada in entradas:
        vid = video_id(entrada)
        url = f"https://www.youtube.com/watch?v={vid}" if vid else ""
        if vid in vistos:
            continue

        def falta(texto):
            no_medidos.append({"entrada": entrada, "id": vid or "", "url": url, "motivo": texto})
        if not vid:
            falta("no es el link de un video de YouTube")
            continue
        vistos.add(vid)
        if O._pedidos["n"] >= tope:
            falta(f"no se midió: se llegó al tope de {tope} pedidos a YouTube")
            continue
        info = O.oembed(vid)
        pag = del_video(vid) or {}
        if not pag and not info:
            vacios += 1
            falta("YouTube no mandó ni la página del video ni sus datos: no existe, es privado, o es el límite de "
                  "pedidos")
            continue
        canal_id = pag.get("canal_id") or canal_por_oembed(info)
        if not canal_id:
            falta("no se pudo saber de qué canal es")
            continue
        if canal_id not in canales:
            canales[canal_id] = O.largos_del_canal(canal_id)
            time.sleep(0.5)
        largos = canales[canal_id]
        mult, mediana = O.medir({"id": vid, "vistas": pag.get("vistas", 0)}, largos)
        if mult is None:
            falta(motivo(vid, largos, pag))
            continue
        yo = next(x for x in largos if x["id"] == vid)
        titulo = info.get("title") or pag.get("titulo") or yo["titulo"]
        v = {"id": vid, "titulo_busqueda": pag.get("titulo") or titulo,
             "canal": info.get("author_name") or pag.get("canal", ""), "canal_id": canal_id,
             "vistas": pag.get("vistas") or yo["vistas"], "dur_s": pag.get("dur_s") or yo["dur_s"],
             "tema": "Radar", "consulta": "", "buscado_en": "", "titulo": titulo,
             "multiplo": mult, "mediana_canal": mediana, "idioma": O.idioma_del_titulo(titulo), "dias": yo["dias"],
             "url": url, "miniatura": f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg", "ya_lo_hiciste": "",
             "fuente": "radar"}
        if pag.get("publicado"):
            v.update(publicado=pag["publicado"], publicado_exacto=True)
        else:   # la edad que muestra YouTube («2 months ago»), aproximada
            v.update(publicado=(datetime.date.today() - datetime.timedelta(days=yo["dias"])).isoformat(),
                     publicado_exacto=False)
        v["idioma_codigo"] = CODIGO.get(v["idioma"], "")
        parecido = max(((O._parecido(v["titulo"], m, set()), m) for m in mios), default=(0, ""))
        v["ya_lo_hiciste"] = parecido[1] if parecido[0] >= 0.6 else ""
        v["no_pasa"] = no_pasa(v, mio_id)
        if v["no_pasa"]:
            v["tema"] = "Radar · no pasa la vara: " + "; ".join(v["no_pasa"])
        medidos.append(v)

    if entradas and vacios == len(vistos) and vistos:
        print("⚠ ninguna página vino con datos: puede ser el límite de pedidos de YouTube. Probá en un rato.")
    medidos.sort(key=lambda v: -v["multiplo"])
    # Claves propias: al juntar con una búsqueda, el embudo de Radar no se suma al de ella.
    embudo = {"Radar: links pasados": len(entradas), "Radar: medidos contra su canal": len(medidos),
              "Radar: pasan la vara": sum(1 for v in medidos if not v["no_pasa"])}
    with open(salida, "w", encoding="utf-8") as f:
        json.dump({"embudo": embudo, "outliers": medidos, "no_medidos": no_medidos, "pedidos": O._pedidos["n"],
                   "sin_medir": len(no_medidos), "mis_titulos": len(mios)}, f, ensure_ascii=False, indent=1)
    for v in medidos:
        print(f"  {str(v['multiplo']).replace('.', ',')}x · {v['canal']} · «{v['titulo']}»"
              + (f" · no pasa: {'; '.join(v['no_pasa'])}" if v["no_pasa"] else "")
              + (f" · parecido a uno tuyo: «{v['ya_lo_hiciste']}»" if v["ya_lo_hiciste"] else ""))
    for x in no_medidos:
        print(f"  sin medir · {x['entrada']} · {x['motivo']}")
    print(f"{len(medidos)} medidos, {len(no_medidos)} sin medir → {salida} · {O._pedidos['n']} pedidos a YouTube")


# ─────────────────────────── juntar corridas ───────────────────────────

def juntar(archivos, salida):
    """Un solo archivo con la forma de resultados.json. Si un video aparece dos veces, queda la primera aparición de
    la búsqueda (pasó todos los filtros), con la fecha exacta si la otra la trae, y `fuente` dice de dónde vino:
    busqueda, radar o busqueda+radar."""
    hoy = datetime.date.today()
    embudo, todos, no_medidos = {}, [], []
    pedidos = sin_medir = mis_titulos = 0
    for archivo in archivos:
        with open(archivo, encoding="utf-8") as f:
            r = json.load(f)
        for k, n in (r.get("embudo") or {}).items():
            embudo[k] = embudo.get(k, 0) + (n if isinstance(n, int) else 0)
        pedidos += r.get("pedidos") or 0
        sin_medir += r.get("sin_medir") or 0
        mis_titulos = max(mis_titulos, r.get("mis_titulos") or 0)
        no_medidos += r.get("no_medidos") or []
        todos += [dict(v, fuente=v.get("fuente") or "busqueda") for v in r.get("outliers") or []]
    todos.sort(key=lambda v: v["fuente"] != "busqueda")   # estable: la búsqueda primero
    por_id = {}
    for v in todos:
        previo = por_id.get(v["id"])
        if previo is None:
            por_id[v["id"]] = v
            continue
        if v["fuente"] not in previo["fuente"].split("+"):
            previo["fuente"] += "+" + v["fuente"]
        if v.get("publicado_exacto") and not previo.get("publicado_exacto"):
            previo.update(publicado=v["publicado"], publicado_exacto=True)
    salen = sorted(por_id.values(), key=lambda v: -v["multiplo"])
    for v in salen:
        v["idioma_codigo"] = CODIGO.get(v.get("idioma"), "")
        if not v.get("publicado"):   # la edad que muestra YouTube («3 weeks ago»), aproximada
            v["publicado"] = (hoy - datetime.timedelta(days=v["dias"])).isoformat()
            v["publicado_exacto"] = False
    embudo["outliers distintos, sin repetir"] = len(salen)
    with open(salida, "w", encoding="utf-8") as f:
        json.dump({"embudo": embudo, "outliers": salen, "no_medidos": no_medidos, "pedidos": pedidos,
                   "sin_medir": sin_medir, "mis_titulos": mis_titulos}, f, ensure_ascii=False, indent=1)
    print("\n".join(f"  {k}: {n}" for k, n in embudo.items()))
    print("múltiplo\tidioma\tdías\tvistas\tmediana\tmin\tfuente\tid\tcanal\ttítulo\tmarcas")
    for v in salen:
        marcas = "; ".join(filter(None, [f"no pasa: {', '.join(v['no_pasa'])}" if v.get("no_pasa") else "",
                                         f"parecido a uno tuyo: {v['ya_lo_hiciste']}" if v.get("ya_lo_hiciste") else "",
                                         "" if v["idioma_codigo"] else f"idioma sin código: {v.get('idioma')}"]))
        print("\t".join(str(x) for x in (v["multiplo"], v["idioma_codigo"] or v.get("idioma"), v["dias"], v["vistas"],
                                         v["mediana_canal"], v["dur_s"] // 60, v["fuente"], v["id"], v["canal"],
                                         v["titulo"], marcas or "-")))
    for x in no_medidos:
        print(f"sin medir\t{x.get('entrada', '')}\t{x.get('motivo', '')}")
    print(f"{len(salen)} videos → {salida}")


def main():
    ap = argparse.ArgumentParser(description="Mide videos sueltos con la vara de outliers.py y junta corridas.")
    sub = ap.add_subparsers(dest="accion", required=True)
    m = sub.add_parser("medir", help="mide links o ids de videos contra su canal")
    m.add_argument("links", nargs="+")
    m.add_argument("--salida", default="radar.json")
    m.add_argument("--mi-canal", default="", help="tu canal (@usuario o el id UC…), para marcar lo que ya grabaste")
    m.add_argument("--tope", type=int, default=250, help="cuántos pedidos a YouTube como mucho")
    j = sub.add_parser("juntar", help="junta resultados de outliers.py buscar y de medir, sin repetir videos")
    j.add_argument("archivos", nargs="+")
    j.add_argument("--salida", default="resultados.json")
    a = ap.parse_args()
    if a.accion == "medir":
        medir_links(a.links, a.salida, a.mi_canal, a.tope)
    else:
        juntar(a.archivos, a.salida)


if __name__ == "__main__":
    main()
