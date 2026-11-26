#!/usr/bin/env python3
"""
Genera imágenes con OpenAI gpt-image-2 y las guarda en disco.
Uso, desde la raíz del repositorio:
  python .claude/skills/generar-imagen/scripts/generate.py --prompt "..." --output workspace/imagenes/<carpeta>/imagen.png --size 1024x1024 --quality medium

Para imágenes con referencia (preservación de identidad, edits):
  python .claude/skills/generar-imagen/scripts/generate.py --prompt "..." --output path.png --size 1536x864 --quality high --reference foto.jpg

Para miniaturas con logo y estilo de referencia:
  python .claude/skills/generar-imagen/scripts/generate.py --prompt "..." --output path.png --size 1536x864 --quality high \
    --reference brand/assets/refs/frontal.jpg \
    --logo brand/assets/logos/herramienta.png \
    --reference-style workspace/imagenes/<carpeta-previa>/yt-thumbnail-previo.png

La clave es OPENAI_API_KEY, del entorno o del .env de la raíz (lo lee tools/studio_config.py; nunca se
imprime). Necesita la librería openai: `uv sync --extra images` o `pip install -e ".[images]"`.

Códigos de salida: 0 bien (también --dry-run); 1 error; 3 falta configurar (sin OPENAI_API_KEY).

Documentación del modelo: https://platform.openai.com/docs/guides/image-generation
"""

import sys
import os
import json
import argparse
import base64

# La consola de Windows arranca en cp1252 y este script imprime tildes, "≤" y
# JSON con ensure_ascii=False. Sin esto, `--help` y cualquier error con acento
# terminan en UnicodeEncodeError en vez de en el mensaje que había que leer.
for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):  # stream redirigido o ya fijado
        pass


EXIT_FAILED, EXIT_NOT_CONFIGURED = 1, 3


def find_root() -> str | None:
    """La raíz del estudio: la primera carpeta, subiendo desde este archivo, con el marcador .studio-root."""
    current = os.path.dirname(os.path.abspath(__file__))
    while True:
        if os.path.isfile(os.path.join(current, ".studio-root")):
            return current
        parent = os.path.dirname(current)
        if parent == current:
            return None
        current = parent


def openai_key() -> str | None:
    """OPENAI_API_KEY del entorno o del .env de la raíz, con tools/studio_config.py. Nunca se imprime."""
    root = find_root()
    if root:
        sys.path.insert(0, os.path.join(root, "tools"))
        try:
            import studio_config
            return studio_config.secret("OPENAI_API_KEY")
        except Exception:  # noqa: BLE001 — sin la capa de configuración, solo el entorno
            pass
    return os.environ.get("OPENAI_API_KEY") or None


def validate_size(size: str) -> tuple[bool, str]:
    """
    Valida que el size cumpla las reglas de gpt-image-2:
    - Ambos lados múltiplos de 16
    - Max edge < 3840px
    - Ratio largo/corto <= 3:1
    - Total px entre 655.360 y 8.294.400
    """
    try:
        parts = size.lower().split("x")
        if len(parts) != 2:
            return False, f"Formato inválido '{size}'. Usar WxH, ej: 1024x1024"
        w, h = int(parts[0]), int(parts[1])
    except ValueError:
        return False, f"Formato inválido '{size}'. Usar WxH con números enteros, ej: 1536x864"

    if w % 16 != 0 or h % 16 != 0:
        return False, f"Ambos lados deben ser múltiplos de 16. {w}x{h} no cumple ({w%16=}, {h%16=})"

    if max(w, h) >= 3840:
        return False, f"El lado máximo debe ser < 3840px. Recibido: {max(w, h)}px"

    ratio = max(w, h) / min(w, h)
    if ratio > 3:
        return False, f"El ratio largo/corto no puede superar 3:1. Recibido: {ratio:.2f}:1"

    total = w * h
    if total < 655_360:
        return False, f"Total de píxeles muy bajo ({total:,}). Mínimo: 655.360"
    if total > 8_294_400:
        return False, f"Total de píxeles muy alto ({total:,}). Máximo: 8.294.400"

    if max(w, h) > 2560:
        print(
            json.dumps({
                "warning": f"Resolución > 2560px en un lado ({w}x{h}). Tratar como experimental.",
            }),
            file=sys.stderr,
        )

    return True, f"{w}x{h}"


def generate_image(args) -> dict:
    """Llama a la API de OpenAI y devuelve el resultado.

    El orden de los chequeos importa: primero la clave y el tamaño, que no
    necesitan la librería. Así una máquina sin `openai` instalado igual entera
    de que le falta la clave, en vez de descubrirlo recién después de instalar.
    """
    api_key = openai_key()
    if not api_key:
        return {
            "success": False,
            "error": (
                "Falta configurar OpenAI: OPENAI_API_KEY no tiene valor. Es una clave PAGA de la API "
                "de OpenAI (no alcanza la suscripción de ChatGPT). Se conecta con /conectar, bloque "
                "OpenAI: la clave se pega en .env desde el editor (python tools/setup/connections.py "
                "abrir) y se prueba con python tools/setup/connections.py probar openai. Sin eso esta "
                "capacidad no corre: no hay modo degradado."
            ),
            "falta": "OPENAI_API_KEY",
        }

    valid, size_msg = validate_size(args.size)
    if not valid:
        return {"success": False, "error": f"Size inválido: {size_msg}"}

    # Verificar las referencias antes de tocar la API: un path mal escrito no se
    # paga. Lo mismo hace el modo edit más abajo, pero ahí ya se gastó el turno.
    for ref_path in (args.reference or []) + (args.logo or []) + ([args.reference_style] if args.reference_style else []):
        if not os.path.isfile(ref_path):
            return {"success": False, "error": f"Archivo de referencia no encontrado: {ref_path}"}

    if args.dry_run:
        return {
            "success": True,
            "dry_run": True,
            "nota": "No se llamó a la API y no se gastó nada.",
            "output": os.path.abspath(args.output),
            "model": args.model,
            "size": args.size,
            "quality": args.quality,
            "n": args.n,
            "prompt_chars": len(args.prompt),
            "references_breakdown": {
                "identity": list(args.reference or []),
                "logos": list(args.logo or []),
                "style": [args.reference_style] if args.reference_style else [],
            },
        }

    try:
        from openai import OpenAI
    except ImportError:
        return {
            "success": False,
            "error": "Falta la librería openai: `uv sync --extra images` o `pip install -e \".[images]\"` desde la raíz.",
        }

    client = OpenAI(api_key=api_key)

    # Consolidar todas las referencias en orden:
    # 1. identity references (--reference), 2. logos (--logo), 3. style reference (--reference-style)
    all_references = []
    references_breakdown = {"identity": [], "logos": [], "style": []}

    for ref_path in (args.reference or []):
        all_references.append(ref_path)
        references_breakdown["identity"].append(ref_path)

    for logo_path in (args.logo or []):
        all_references.append(logo_path)
        references_breakdown["logos"].append(logo_path)

    if args.reference_style:
        all_references.append(args.reference_style)
        references_breakdown["style"].append(args.reference_style)

    try:
        if all_references:
            # Modo edit: una o más imágenes de referencia
            images = []
            for ref_path in all_references:
                if not os.path.isfile(ref_path):
                    return {"success": False, "error": f"Archivo de referencia no encontrado: {ref_path}"}
                images.append(open(ref_path, "rb"))

            try:
                response = client.images.edit(
                    model=args.model,
                    image=images[0] if len(images) == 1 else images,
                    prompt=args.prompt,
                    size=args.size,
                    quality=args.quality,
                    n=args.n,
                    output_format="png",
                )
            finally:
                for f in images:
                    f.close()
        else:
            # Modo generate: solo texto
            generate_kwargs = dict(
                model=args.model,
                prompt=args.prompt,
                size=args.size,
                quality=args.quality,
                n=args.n,
                output_format="png",
            )
            if args.background and args.background != "auto":
                generate_kwargs["background"] = args.background

            response = client.images.generate(**generate_kwargs)

        # Guardar la primera imagen — con output_format="png" los bytes vienen en b64_json
        image_data = response.data[0].b64_json
        img_bytes = base64.b64decode(image_data)

        output_path = os.path.abspath(args.output)
        os.makedirs(os.path.dirname(output_path), exist_ok=True)
        with open(output_path, "wb") as f:
            f.write(img_bytes)

        result = {
            "success": True,
            "path": output_path,
            "model": args.model,
            "size": args.size,
            "quality": args.quality,
            "n": args.n,
            "variants_generated": len(response.data),
            "references_breakdown": references_breakdown,
        }

        # Si se pidieron N variaciones, guardar las extras con sufijo
        if args.n > 1 and len(response.data) > 1:
            extra_paths = []
            base, ext = os.path.splitext(output_path)
            for i, img in enumerate(response.data[1:], start=2):
                extra_path = f"{base}-v{i}{ext}"
                with open(extra_path, "wb") as f:
                    f.write(base64.b64decode(img.b64_json))
                extra_paths.append(extra_path)
            result["extra_paths"] = extra_paths

        return result

    except Exception as e:
        error_msg = str(e)
        if "invalid_api_key" in error_msg.lower() or "authentication" in error_msg.lower():
            return {"success": False, "error": "La API rechazó la clave: revisá OPENAI_API_KEY con /conectar (bloque OpenAI)."}
        if "rate_limit" in error_msg.lower():
            return {"success": False, "error": f"Rate limit alcanzado. Intentar en unos segundos. ({error_msg})"}
        if "billing" in error_msg.lower() or "quota" in error_msg.lower():
            return {"success": False, "error": f"Problema de facturación o cuota agotada en OpenAI. ({error_msg})"}
        return {"success": False, "error": error_msg}


def main():
    parser = argparse.ArgumentParser(
        description="Genera imágenes con OpenAI gpt-image-2",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Ejemplos:
  # Generación básica
  python .claude/skills/generar-imagen/scripts/generate.py \\
    --prompt "Photorealistic top-down view of a green notebook on white background" \\
    --output workspace/imagenes/2026-12-01-prueba/generico-prueba.png \\
    --size 1024x1024 --quality low

  # Miniatura de YouTube con foto de referencia
  python .claude/skills/generar-imagen/scripts/generate.py \\
    --prompt "YouTube thumbnail. Person from Image 1 centered, surprised expression. Dark background. Text: 'MY TOOL' bold white top-right. Do not change face or hair." \\
    --output workspace/imagenes/2026-12-01-mi-video/yt-thumbnail-mi-video.png \\
    --size 1536x864 --quality high \\
    --reference brand/assets/refs/frontal.jpg

  # Miniatura de YouTube con logo y el estilo de una miniatura previa
  python .claude/skills/generar-imagen/scripts/generate.py \\
    --prompt "Dark background. Image 1: the channel host. Image 2: tool logo, top-left. Visual style (preserve exactly): <Visual DNA>. Text: 'A VS B' bold white top-right. Do not change face, hair, skin tone, body shape, or pose from Image 1. Preserve exact geometry and colors of Image 2." \\
    --output workspace/imagenes/2026-12-01-a-vs-b/yt-thumbnail-a-vs-b.png \\
    --size 1536x864 --quality high \\
    --reference brand/assets/refs/frontal.jpg \\
    --logo brand/assets/logos/herramienta.png \\
    --reference-style workspace/imagenes/2026-11-20-serie/yt-thumbnail-serie.png
        """,
    )

    parser.add_argument("--prompt", required=True, help="Prompt completo para la imagen (en inglés)")
    parser.add_argument("--output", required=True, help="Ruta donde guardar la imagen PNG")
    parser.add_argument(
        "--size",
        required=True,
        help="Resolución WxH (ej: 1024x1024, 1536x864). Reglas gpt-image-2: múltiplos de 16, max edge < 3840px, ratio ≤ 3:1",
    )
    parser.add_argument(
        "--quality",
        required=True,
        choices=["low", "medium", "high", "auto"],
        help="Calidad: low (draft/volumen), medium (baseline), high (texto fino/identidad/output final)",
    )
    parser.add_argument(
        "--reference",
        action="append",
        metavar="PATH",
        help="Foto de identidad de la persona. Repetible. Activa modo images.edit. Aparece primero en el prompt como 'Image 1'.",
    )
    parser.add_argument(
        "--logo",
        action="append",
        metavar="PATH",
        help="Logo de empresa/herramienta. Repetible. Se agrega como imagen de referencia adicional después de --reference.",
    )
    parser.add_argument(
        "--reference-style",
        metavar="PATH",
        dest="reference_style",
        help="Imagen de estilo (miniatura previa) para extraer Visual DNA. Se agrega al final de las referencias.",
    )
    parser.add_argument("--n", type=int, default=1, help="Cantidad de variaciones a generar (default: 1)")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        dest="dry_run",
        help="Verifica la clave, el tamaño y que existan las referencias, imprime lo que se iba a mandar y sale. No llama a la API y no gasta.",
    )
    parser.add_argument(
        "--background",
        choices=["transparent", "opaque", "auto"],
        default="auto",
        help="Tipo de fondo (default: auto). transparent útil para infografías/logos",
    )
    parser.add_argument(
        "--model",
        default="gpt-image-2",
        choices=["gpt-image-2", "gpt-image-1.5", "gpt-image-1-mini", "gpt-image-1"],
        help="Modelo a usar (default: gpt-image-2)",
    )

    args = parser.parse_args()

    result = generate_image(args)
    print(json.dumps(result, ensure_ascii=False, indent=2))

    if not result.get("success"):
        sys.exit(EXIT_NOT_CONFIGURED if result.get("falta") else EXIT_FAILED)


if __name__ == "__main__":
    main()
