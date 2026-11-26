# -*- coding: utf-8 -*-
"""Busca OUTLIERS en YouTube (videos que le ganaron por mucho a su propio canal) sobre TUS temas, en 15 idiomas, sin
API de YouTube y sin cuota: lee las mismas páginas que ves en el navegador.

    python outliers.py buscar consultas.json [--salida resultados.json] [--tope 250]
        busca, mide cada canal y deja los outliers (y cuántos quedaron en cada filtro) en resultados.json
    python outliers.py informe resultados.json [--traducciones traducciones.json] [--salida informe.html]
        el informe para mirar: la miniatura, el título original con su traducción, el canal y los números

consultas.json lo arma Claude con el agent investigar-yt-tema desde brand/temas.md: tus temas, cómo se busca cada
uno en cada idioma, las palabras que tienen que estar en el título (en todos los idiomas), lo que no querés ver y tu
canal.

Cómo se mide (la vara; los números salen de "outliers" en config.json, y estos son los de partida):
- **Más de 20.000 vistas y 8 minutos o más.** Lo que tiene menos no es una idea probada ni el formato largo.
- **El múltiplo** = las vistas del video, ajustadas por la edad, contra la mediana de los 15 videos largos del canal
  más cercanos en el tiempo. Outlier = **entre 3x y 60x**: arriba de 60x casi siempre es un canal chico con un
  golpe de suerte.
- **El canal tiene que tener mediana de 3.000 vistas o más.** Sin esto el múltiplo miente: un canal de 60 vistas
  por video con uno de 250.000 da 4.000x y no te enseña nada.
- **El título tiene que nombrar el tema.** La búsqueda trae mucho ruido que pasa todo lo demás.
- **Que no lo hayas hecho ya:** se compara contra los títulos de tu canal.

Trampas que ya pasaron (están resueltas acá):
- YouTube TRADUCE los títulos según el idioma con que buscás: el título real sale de oEmbed.
- Hay límite de pedidos: después de ~250 seguidos, las páginas vuelven vacías SIN error. Por eso hay `--tope` y
  una pausa entre pedidos; una tanda entera en cero es el límite, no que no haya outliers.
- YouTube está probando otro formato de página (los datos en un bloque aparte): se leen los dos.
- «1.5 million» no es 15.000: los números se leen con su unidad.
"""
import argparse
import html as H
import json
import math
import os
import re
import shutil
import statistics
import subprocess
import sys
import time
import unicodedata
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

for _s in ("stdout", "stderr"):
    try:
        getattr(sys, _s).reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, OSError):
        pass

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36"
SIN_VENTANA = 0x08000000 if os.name == "nt" else 0
# idioma → país con que se busca (el idioma del buscador no es el del video: eso se mira en el título)
PAISES = {"es": "MX", "pt": "BR", "en": "US", "hi": "IN", "ru": "RU", "zh-Hans": "TW", "ja": "JP", "ko": "KR",
          "de": "DE", "fr": "FR", "tr": "TR", "id": "ID", "ar": "SA", "it": "IT", "vi": "VN"}


def _vara():
    """La vara de config.json ("outliers"), con los valores de partida donde falte. Funciona también con
    `python -I` y fuera del repositorio: sin studio_config, quedan los de partida."""
    vara = {"min_views": 20000, "min_minutes": 8, "min_channel_median": 3000, "multiple_min": 3, "multiple_max": 60}
    try:
        sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
        import studio_config
        vara.update(studio_config.config().get("outliers") or {})
    except Exception as error:  # noqa: BLE001 — sin la configuración, la vara de partida
        print(f"aviso: no pude leer la vara de config.json ({error}); uso la de partida", file=sys.stderr)
    return (int(vara["min_views"]), int(float(vara["min_minutes"]) * 60), int(vara["min_channel_median"]),
            float(vara["multiple_min"]), float(vara["multiple_max"]))


MIN_VISTAS, MIN_SEG, MIN_MEDIANA, MULT_MIN, MULT_MAX = _vara()
MAS_VISTAS_DEL_ANO = "CAMSAggF"   # el filtro «este año, por cantidad de vistas» del buscador
_pedidos = {"n": 0}


# ─────────────────────────── traer páginas ───────────────────────────

def traer(url, timeout=30):
    """Una página como texto. Con curl (viene con Windows 10/11, Mac y Linux): en algunas PC la conexión de Python a
    Google se cuelga sin respetar el tiempo. Si no hay curl, con Python."""
    _pedidos["n"] += 1
    cab = {"User-Agent": UA, "Accept-Language": "en-US,en;q=0.8", "Cookie": "CONSENT=YES+1; SOCS=CAI"}
    if shutil.which("curl"):
        cmd = ["curl", "-s", "-L", "--compressed", "--max-time", str(timeout)]
        for k, v in cab.items():
            cmd += ["-H", f"{k}: {v}"]
        r = subprocess.run(cmd + [url], capture_output=True, timeout=timeout + 15, creationflags=SIN_VENTANA)
        return r.stdout.decode("utf-8", "replace") if r.returncode == 0 else ""
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=cab), timeout=timeout) as r:
            return r.read().decode("utf-8", "replace")
    except Exception:  # noqa: BLE001 — una página que no vino es una página vacía: se sigue
        return ""


def datos_iniciales(pagina):
    """El árbol de datos de una página de YouTube, en cualquiera de los dos formatos que manda."""
    for patron in (r"var ytInitialData = (\{.*?\});</script>",
                   r'<script[^>]*id="yt-initial-data"[^>]*>(\{.*?\})</script>'):
        m = re.search(patron, pagina, re.S)
        if m:
            try:
                return json.loads(m.group(1))
            except ValueError:
                pass
    return None


def _juntar(o, clave, out):
    if isinstance(o, dict):
        if clave in o:
            out.append(o[clave])
        for v in o.values():
            _juntar(v, clave, out)
    elif isinstance(o, list):
        for v in o:
            _juntar(v, clave, out)
    return out


def _texto(x):
    if not isinstance(x, dict):
        return ""
    return x.get("simpleText") or "".join(r.get("text", "") for r in x.get("runs", []))


def _digitos(t):
    """«1.234.567 vistas», «1 234 567 просмотров», «١٢٣٤ مشاهدة» → 1234567 (el número exacto, en cualquier idioma)."""
    t = "".join(str(unicodedata.digit(ch)) if ch.isdigit() else ch for ch in (t or ""))
    d = re.sub(r"\D", "", t)
    return int(d) if d else 0


def _num(t):
    """«18K views» / «1.5 million views» / «950 views» → int (las páginas en inglés). Primero la unidad: «1.5 million»
    no es 15.000."""
    t = (t or "").lower().replace("\xa0", " ")
    m = re.search(r"(\d[\d.,]*)\s*(million|billion|thousand|k|m|b)?\b", t)
    if not m:
        return 0
    num, unidad = m.group(1), m.group(2) or ""
    mult = {"thousand": 1e3, "k": 1e3, "million": 1e6, "m": 1e6, "billion": 1e9, "b": 1e9}.get(unidad, 1)
    num = num.replace(",", ".") if mult != 1 else num.replace(".", "").replace(",", "")
    try:
        return int(round(float(num) * mult))
    except ValueError:
        return 0


def _segundos(dur):
    return sum(int(x) * 60 ** i for i, x in enumerate(reversed(dur.split(":")))) if re.fullmatch(r"[\d:]+", dur or "") else 0


def _dias(hace):
    """«3 weeks ago» → 21 (aproximado: alcanza, porque la madurez satura a las 3 semanas)."""
    m = re.search(r"(\d+)\s*(second|minute|hour|day|week|month|year)", hace or "", re.I)
    if not m:
        return None
    return int(m.group(1)) * {"second": 0, "minute": 0, "hour": 0, "day": 1, "week": 7, "month": 30, "year": 365}[m.group(2).lower()]


# ─────────────────────────── buscar ───────────────────────────

def buscar_una(consulta, idioma, por_vistas):
    url = ("https://www.youtube.com/results?search_query=" + urllib.parse.quote(consulta)
           + f"&hl={idioma}&gl={PAISES.get(idioma, 'US')}" + (f"&sp={MAS_VISTAS_DEL_ANO}" if por_vistas else ""))
    d = datos_iniciales(traer(url))
    out = []
    for v in _juntar(d or {}, "videoRenderer", []):
        canal = ((v.get("ownerText") or {}).get("runs") or [{}])[0]
        out.append({"id": v.get("videoId"), "titulo_busqueda": _texto(v.get("title")),
                    "canal": canal.get("text", ""),
                    "canal_id": ((canal.get("navigationEndpoint") or {}).get("browseEndpoint") or {}).get("browseId", ""),
                    "vistas": _digitos(_texto(v.get("viewCountText"))), "dur_s": _segundos(_texto(v.get("lengthText")))})
    return [x for x in out if x["id"] and x["canal_id"]]


def oembed(video_id):
    """El título REAL (el buscador lo traduce según el idioma con que buscaste)."""
    t = traer("https://www.youtube.com/oembed?format=json&url=" + urllib.parse.quote(f"https://www.youtube.com/watch?v={video_id}"), 20)
    try:
        return json.loads(t)
    except ValueError:
        return {}


def largos_del_canal(canal_id):
    """Los videos largos de la pestaña «Videos» del canal (hasta ~30): título, vistas y hace cuántos días."""
    d = datos_iniciales(traer(f"https://www.youtube.com/channel/{canal_id}/videos?hl=en&gl=US", 40))
    out = []
    for v in _juntar(d or {}, "lockupViewModel", []):
        s = json.dumps(v, ensure_ascii=False)
        etiquetas = re.findall(r'"accessibilityLabel": "([^"]+)"', s)
        vistas = next((p for p in etiquetas if re.search(r"views?$", p)), "")
        hace = next((p for p in etiquetas if re.search(r"ago$", p)), "")
        dur = next(iter(re.findall(r'"text": "([0-9:]+)"', s)), "")
        tit = (((v.get("metadata") or {}).get("lockupMetadataViewModel") or {}).get("title") or {}).get("content", "")
        out.append({"id": v.get("contentId"), "titulo": tit, "vistas": _num(vistas), "dur_s": _segundos(dur), "dias": _dias(hace)})
    for v in _juntar(d or {}, "videoRenderer", []):   # el formato de antes, por si vuelve
        out.append({"id": v.get("videoId"), "titulo": _texto(v.get("title")), "vistas": _num(_texto(v.get("viewCountText"))),
                    "dur_s": _segundos(_texto(v.get("lengthText"))), "dias": _dias(_texto(v.get("publishedTimeText")))})
    return [x for x in out if x["id"] and x["dur_s"] > 180 and x["dias"] is not None]


def _madurez(dias):
    """Cuánto de sus vistas junta un video a esa edad (satura a las 3 semanas): así se compara uno de 2 días con uno de 2 meses."""
    return math.log(1 + min(max(dias, 1), 21)) / math.log(22)


def medir(video, largos):
    """(múltiplo, mediana del canal) contra los 15 largos del canal más cercanos en el tiempo; None si no se puede."""
    yo = next((x for x in largos if x["id"] == video["id"]), None)
    if yo is None:   # más viejo que la lista del canal: sin con qué compararlo
        return None, None
    otros = sorted((x for x in largos if x["id"] != video["id"]), key=lambda x: abs(x["dias"] - yo["dias"]))[:15]
    if len(otros) < 4:
        return None, None
    ref = statistics.median(x["vistas"] / _madurez(x["dias"]) for x in otros)
    mediana = statistics.median(x["vistas"] for x in otros)
    return (round(max(yo["vistas"], video["vistas"]) / _madurez(yo["dias"]) / ref, 1) if ref else None), int(mediana)


def idioma_del_titulo(t):
    """El idioma real del video, por el alfabeto y por las palabras chicas (el del buscador no sirve)."""
    for patron, lang in ((r"[぀-ヿ]", "japonés"), (r"[가-힯]", "coreano"), (r"[一-鿿]", "chino"),
                         (r"[؀-ۿ]", "árabe"), (r"[Ѐ-ӿ]", "ruso"), (r"[ऀ-ॿ]", "hindi"),
                         (r"[ạảấầẩậắằẳặẹẻếềểệỉịọỏốồổộớờởợụủứừửựỳỵỷđ]", "vietnamita")):
        if re.search(patron, t or "", re.I):
            return lang
    palabras = set(re.findall(r"[a-záéíóúâêôãõçñüöäàèìòùğışı]+", (t or "").lower()))
    claves = {"español": {"el", "la", "los", "las", "de", "que", "cómo", "como", "para", "con", "tu", "sin", "en", "y", "gratis"},
              "portugués": {"você", "voce", "como", "para", "com", "não", "nao", "seu", "sua", "uma", "do", "da", "grátis"},
              "inglés": {"the", "how", "to", "with", "your", "and", "of", "for", "in", "is", "my", "this", "you"},
              "alemán": {"der", "die", "das", "und", "mit", "wie", "für", "ein", "eine", "ich"},
              "francés": {"le", "les", "des", "avec", "comment", "pour", "et", "un", "une", "votre"},
              "italiano": {"il", "come", "per", "con", "della", "che", "una", "gli"},
              "turco": {"ve", "ile", "nasıl", "için", "bir", "bu"},
              "indonesio": {"dan", "cara", "untuk", "dengan", "yang", "ini"}}
    puntos = {k: len(palabras & v) for k, v in claves.items()}
    mejor = max(puntos, key=puntos.get)
    return mejor if puntos[mejor] else "inglés"


def _normal(t):
    t = unicodedata.normalize("NFKD", (t or "").lower())
    return "".join(ch for ch in t if not unicodedata.combining(ch))


def _parecido(a, b, fuera):
    """Cuánto se parecen dos títulos SIN las palabras del tema (todos los del tema las comparten): hacen falta 3 en común."""
    pa = {w for w in re.findall(r"\w{4,}", _normal(a)) if w not in fuera}
    pb = {w for w in re.findall(r"\w{4,}", _normal(b)) if w not in fuera}
    comun = pa & pb
    return len(comun) / max(1, min(len(pa), len(pb))) if len(comun) >= 3 else 0.0


def mi_canal(canal):
    """El id y los títulos de los videos de TU canal (`@usuario` o el id que empieza con UC)."""
    canal = (canal or "").strip()
    if not canal:
        return "", []
    url = (f"https://www.youtube.com/{canal}/videos?hl=en" if canal.startswith("@")
           else f"https://www.youtube.com/channel/{canal}/videos?hl=en")
    d = datos_iniciales(traer(url, 40)) or {}
    meta = (_juntar(d, "channelMetadataRenderer", []) or [{}])[0]
    titulos = [((x.get("metadata") or {}).get("lockupMetadataViewModel") or {}).get("title", {}).get("content", "")
               for x in _juntar(d, "lockupViewModel", [])]
    return meta.get("externalId", ""), [t for t in titulos if t]


def buscar(consultas_json, salida, tope=250):
    cfg = json.load(open(consultas_json, encoding="utf-8"))
    vetos = [_normal(v) for v in cfg.get("vetos") or []]
    embudo, todos = {}, {}
    pedidos = [(t["tema"], q, idioma, modo) for t in cfg["temas"] for idioma, qs in (t.get("consultas") or {}).items()
               for q in qs for modo in (False, True)]
    print(f"{len(pedidos)} búsquedas ({len(cfg['temas'])} temas)…", flush=True)

    def una(p):
        tema, q, idioma, modo = p
        time.sleep(0.3)
        return p, buscar_una(q, idioma, modo)
    with ThreadPoolExecutor(4) as ex:
        for (tema, q, idioma, _m), res in ex.map(una, pedidos):
            for v in res:
                todos.setdefault(v["id"], dict(v, tema=tema, consulta=q, buscado_en=idioma))
    embudo["encontrados (distintos)"] = len(todos)
    if not todos and pedidos:
        print("⚠ ninguna búsqueda trajo videos: puede ser el límite de pedidos de YouTube. Probá en un rato.")
    claves = {t["tema"]: [_normal(c) for c in t.get("claves") or []] for t in cfg["temas"]}
    c = [v for v in todos.values() if v["vistas"] >= MIN_VISTAS]
    embudo[f"con {MIN_VISTAS:,} vistas o más".replace(",", ".")] = len(c)
    c = [v for v in c if v["dur_s"] >= MIN_SEG]
    embudo[f"de {MIN_SEG // 60} minutos o más"] = len(c)
    c = [v for v in c if not any(x in _normal(v["titulo_busqueda"]) for x in vetos)]
    embudo["sin lo que no querés ver"] = len(c)
    c = [v for v in c if not claves.get(v["tema"]) or any(x in _normal(v["titulo_busqueda"]) for x in claves[v["tema"]])]
    embudo["con el tema en el título"] = len(c)
    mio_id, mios = mi_canal(cfg.get("mi_canal"))
    c = [v for v in c if not mio_id or v["canal_id"] != mio_id]   # tus propios videos no son ideas nuevas
    embudo["que no son de tu canal"] = len(c)
    c.sort(key=lambda v: -v["vistas"])

    canales, outliers, sin_medir = {}, [], 0
    for v in c:
        if _pedidos["n"] >= tope:
            print(f"⚠ llegué al tope de {tope} pedidos: quedaron {len(c) - c.index(v)} sin medir (los de menos vistas)")
            break
        info = oembed(v["id"])
        v["titulo"] = info.get("title") or v["titulo_busqueda"]
        if v["canal_id"] not in canales:
            canales[v["canal_id"]] = largos_del_canal(v["canal_id"])
            time.sleep(0.5)
        mult, mediana = medir(v, canales[v["canal_id"]])
        if mult is None:
            sin_medir += 1
            continue
        v.update(multiplo=mult, mediana_canal=mediana, idioma=idioma_del_titulo(v["titulo"]),
                 dias=next(x["dias"] for x in canales[v["canal_id"]] if x["id"] == v["id"]),
                 url=f"https://www.youtube.com/watch?v={v['id']}", miniatura=f"https://i.ytimg.com/vi/{v['id']}/hqdefault.jpg")
        outliers.append(v)
    embudo["medidos contra su canal"] = len(outliers)
    outliers = [v for v in outliers if v["mediana_canal"] >= MIN_MEDIANA]
    embudo[f"canal con mediana de {MIN_MEDIANA:,} o más".replace(",", ".")] = len(outliers)
    outliers = [v for v in outliers if MULT_MIN <= v["multiplo"] <= MULT_MAX]
    embudo[f"entre {MULT_MIN:g}x y {MULT_MAX:g}x su canal (outliers)"] = len(outliers)

    for v in outliers:
        fuera = {w for x in claves.get(v["tema"]) or [] for w in x.split()}
        parecido = max(((_parecido(v["titulo"], m, fuera), m) for m in mios), default=(0, ""))
        v["ya_lo_hiciste"] = parecido[1] if parecido[0] >= 0.6 else ""
    outliers.sort(key=lambda v: -v["multiplo"])
    json.dump({"embudo": embudo, "outliers": outliers, "pedidos": _pedidos["n"], "sin_medir": sin_medir,
               "mis_titulos": len(mios)}, open(salida, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("\n".join(f"  {k}: {n}" for k, n in embudo.items()))
    print(f"{len(outliers)} outliers → {salida} · {_pedidos['n']} pedidos a YouTube")


# ─────────────────────────── el informe ───────────────────────────

def _miles(n):
    return f"{int(n):,}".replace(",", ".")


def informe(resultados_json, salida, traducciones=None):
    r = json.load(open(resultados_json, encoding="utf-8"))
    tr = json.load(open(traducciones, encoding="utf-8")) if traducciones else {}
    filas = "".join(f"<tr><td>{H.escape(k)}</td><td>{n}</td></tr>" for k, n in r["embudo"].items())
    tarjetas = []
    for v in r["outliers"]:
        trad = tr.get(v["id"], "")
        tarjetas.append(f"""<article><a href="{v['url']}" target="_blank" rel="noopener"><img src="{v['miniatura']}" alt=""></a>
<div><span class="x">{str(v['multiplo']).replace('.', ',')}x</span> <span class="tema">{H.escape(v['tema'])}</span>
<h3><a href="{v['url']}" target="_blank" rel="noopener">{H.escape(v['titulo'])}</a></h3>
{f'<p class="trad">{H.escape(v["idioma"])}: «{H.escape(trad)}»</p>' if trad and v["idioma"] != "español" else ''}
<p class="dato">{H.escape(v['canal'])} · {_miles(v['vistas'])} vistas · mediana del canal {_miles(v['mediana_canal'])} · {v['dur_s'] // 60} min · hace {v['dias']} días</p>
{f'<p class="ya">⚠ parecido a uno tuyo: «{H.escape(v["ya_lo_hiciste"])}»</p>' if v.get('ya_lo_hiciste') else ''}</div></article>""")
    pagina = f"""<!doctype html><html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Outliers</title><style>
body{{margin:0;background:#0b0b0c;color:#ececec;font:16px/1.5 system-ui,sans-serif}}main{{max-width:1000px;margin:0 auto;padding:32px 16px}}
h1{{font-size:28px;margin:0 0 4px}}.sub{{color:#9a9a9a;margin:0 0 24px}}table{{border-collapse:collapse;margin:0 0 28px}}
td{{padding:4px 14px 4px 0;color:#bdbdbd}}td+td{{color:#fff;font-weight:600}}article{{display:grid;grid-template-columns:260px 1fr;gap:18px;
padding:16px;margin:0 0 14px;border:1px solid #232326;border-radius:14px;background:#121214}}article img{{width:100%;border-radius:10px;display:block}}
h3{{margin:6px 0;font-size:18px}}h3 a{{color:#fff;text-decoration:none}}.x{{background:#34d399;color:#04140d;font-weight:800;border-radius:99px;padding:2px 10px}}
.tema{{color:#9a9a9a;font-size:13px}}.trad{{margin:4px 0;color:#d6d6d6}}.dato{{margin:4px 0;color:#9a9a9a;font-size:14px}}.ya{{color:#f5b041;font-size:14px;margin:4px 0}}
@media(max-width:640px){{article{{grid-template-columns:1fr}}}}</style></head><body><main>
<h1>Outliers de tus temas</h1><p class="sub">{len(r['outliers'])} videos que le ganaron de {MULT_MIN:g}x a {MULT_MAX:g}x a su canal · ordenados del múltiplo más alto al más bajo</p>
<table>{filas}</table>{''.join(tarjetas) or '<p>No quedó ninguno con la vara. Probá con otras búsquedas o más idiomas.</p>'}</main></body></html>"""
    open(salida, "w", encoding="utf-8").write(pagina)
    print(f"informe: {salida}")


def main():
    ap = argparse.ArgumentParser(description="Outliers de YouTube sobre tus temas, en 15 idiomas, sin API.")
    sub = ap.add_subparsers(dest="accion", required=True)
    b = sub.add_parser("buscar")
    b.add_argument("consultas")
    b.add_argument("--salida", default="resultados.json")
    b.add_argument("--tope", type=int, default=250, help="cuántos pedidos a YouTube como mucho (después vuelven vacíos)")
    i = sub.add_parser("informe")
    i.add_argument("resultados")
    i.add_argument("--traducciones", help="un JSON {id del video: traducción literal del título}")
    i.add_argument("--salida", default="informe.html")
    a = ap.parse_args()
    if a.accion == "buscar":
        buscar(a.consultas, a.salida, a.tope)
    else:
        informe(a.resultados, a.salida, a.traducciones)


if __name__ == "__main__":
    main()
