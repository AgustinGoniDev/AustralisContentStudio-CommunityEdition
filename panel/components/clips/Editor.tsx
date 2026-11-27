"use client";

import { useRouter } from "next/navigation";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { mmss } from "@/components/clips/formato";
import { Progreso } from "@/components/clips/Progreso";
import {
  ValoresVideo,
  editarVideo,
  opcionesDeEdicion,
  type EdicionVideo,
} from "@/components/clips/ValoresVideo";
import {
  TONO_VEREDICTO,
  VistaClip,
  type EdicionClip,
  type Fila,
  type Veredicto,
} from "@/components/clips/VistaClip";
import { Badge, Punto, Vacio } from "@/components/primitivas";
import {
  VELOCIDAD_POR_DEFECTO,
  clipsEfectivos,
  cuentaIncluidos,
  estadoDelRender,
  type AjusteMomento,
  type AjusteOpciones,
  type EstadoTrabajo,
} from "@/lib/modulos/clips";
import type { VeredictoClip } from "@/lib/modulos/curar";

/**
 * One video, one clip at a time: the player, the fields that produce that
 * clip, its verdict, and underneath the values that belong to the whole video.
 *
 * It polls instead of holding a socket because three different writers touch
 * that folder -- a person in Claude Code, the cutter and this panel -- and none
 * of them can call the browser. While a run is on it asks every two seconds, the cadence the
 * cutter writes at; at rest, every thirty, enough to notice a run started from
 * the terminal. A hidden tab asks nothing, and a request is never sent while the
 * previous one is still out, so a slow server is not piled on.
 *
 * The edits live here and not inside the view that shows them: moving to the
 * next clip must not throw an unsaved correction away. Every save goes through
 * one function under one optimistic lock (`visto`); a second save path would
 * race the first over the same file. Saving is always followed by a run, and
 * the run is as small as the change: one clip's edits render that clip, the
 * video's values render them all.
 *
 * The keyboard is the interface for curating: J discards, K approves, L moves
 * on. Going through forty clips with a mouse is the kind of chore that makes a
 * person stop going through them.
 */

const POLL_CORRIENDO_MS = 2000;
const POLL_REPOSO_MS = 30_000;

/** Why no run can start, and the two or three words that say so on screen. */
type Bloqueo = { porque: string; aviso: string | null };

/** Where a key press should be left alone: typing, choosing, or pressing a focused control. */
const EN_CAMPO = "input, select, textarea, button, summary";

export function Editor({
  inicial,
  veredictos,
  puedeDecidir,
  motivoSinDecidir,
}: {
  inicial: EstadoTrabajo;
  veredictos: Veredicto[];
  puedeDecidir: boolean;
  motivoSinDecidir: string | null;
}) {
  const router = useRouter();
  const [estado, setEstado] = useState<EstadoTrabajo>(inicial);
  const [ediciones, setEdiciones] = useState<Record<number, EdicionClip>>({});
  const [edicionVideo, setEdicionVideo] = useState<EdicionVideo>({});
  const [decididos, setDecididos] = useState<Record<string, Veredicto>>(() => porArchivo(veredictos));
  const [seleccion, setSeleccion] = useState<number | null>(null);
  const [nota, setNota] = useState("");
  const [sonido, setSonido] = useState(false);
  const [valoresAbiertos, setValoresAbiertos] = useState(() => inicial.clips.length === 0);
  const [lanzando, setLanzando] = useState(false);
  const [decidiendo, setDecidiendo] = useState(false);
  const [fallo, setFallo] = useState<string | null>(null);
  const [conflicto, setConflicto] = useState(false);

  // The interval closes over its first render, so what it needs in order to
  // decide whether to adopt an update has to be read through a ref.
  const edicionesRef = useRef(ediciones);
  edicionesRef.current = ediciones;
  const edicionVideoRef = useRef(edicionVideo);
  edicionVideoRef.current = edicionVideo;
  const vistoRef = useRef(estado.visto);
  vistoRef.current = estado.visto;
  const corriendoRef = useRef(estaCorriendo(inicial));
  // `estado` is seeded once from `inicial`, so the refresh after launching a run
  // does not reach it. Launching asks the poll to look right away instead.
  const consultarAhoraRef = useRef<() => void>(() => {});

  // The page re-reads the verdicts from the database when a run ends, and the
  // database is the source of truth for them. Adopting the new prop keeps the
  // badges from claiming "pendiente" over a verdict that is actually stored --
  // and a clip that was rendered again comes back as pending, with `antes`.
  useEffect(() => setDecididos(porArchivo(veredictos)), [veredictos]);

  useEffect(() => {
    let vivo = true;
    let enVuelo = false;
    let otraVez = false;
    let timer: ReturnType<typeof setTimeout> | null = null;
    const controller = new AbortController();

    const cancelarTimer = () => {
      if (timer) clearTimeout(timer);
      timer = null;
    };

    const programar = (ms: number) => {
      cancelarTimer();
      if (!vivo || document.hidden) return;
      timer = setTimeout(() => void tick(), ms);
    };

    const tick = async () => {
      if (!vivo || enVuelo) return;
      cancelarTimer();
      enVuelo = true;
      // Anything short of a good answer waits the long interval: a server that
      // is down or saturated is not asked again every two seconds.
      let siguiente = POLL_REPOSO_MS;
      try {
        const r = await fetch(`/api/clips/estado?slug=${encodeURIComponent(inicial.slug)}`, {
          signal: controller.signal,
        });
        if (!r.ok) return;
        const nuevo = (await r.json()) as EstadoTrabajo;
        if (!vivo) return;

        // A run that just ended leaves new files and, with them, verdicts this
        // screen only knows through the server. Asking for the page again is
        // what re-reads them; the poll alone cannot, it reads no database.
        const corriendo = estaCorriendo(nuevo);
        if (corriendoRef.current && !corriendo) router.refresh();
        corriendoRef.current = corriendo;
        siguiente = corriendo ? POLL_CORRIENDO_MS : POLL_REPOSO_MS;

        // A poll that left before one of this screen's own saves comes back
        // with the plan as it was then. It is older than what is on screen,
        // not a change made by somebody else.
        const actual = vistoRef.current;
        if (nuevo.visto !== null && actual !== null && nuevo.visto < actual) {
          setEstado((previo) => ({ ...nuevo, plan: previo.plan, visto: previo.visto, planRoto: previo.planRoto }));
          return;
        }

        // An unsaved edit is never thrown away by a poll. If the file moved
        // underneath while something was typed, the screen says so and the
        // person decides; adopting silently would delete their work.
        const hayEdiciones =
          Object.keys(edicionesRef.current).length > 0 || Object.keys(edicionVideoRef.current).length > 0;
        if (hayEdiciones && nuevo.visto !== actual) {
          setConflicto(true);
          setEstado((previo) => ({ ...nuevo, plan: previo.plan, visto: previo.visto, planRoto: previo.planRoto }));
          return;
        }
        setEstado(nuevo);
      } catch (error) {
        // A failed poll is a missing update, not an event: the screen keeps
        // showing the last thing it read, and the console says why.
        if (!(error instanceof DOMException && error.name === "AbortError")) console.warn("No pude leer el estado del video.", error);
      } finally {
        enVuelo = false;
        if (otraVez) {
          otraVez = false;
          programar(0);
        } else {
          programar(siguiente);
        }
      }
    };

    // A request already out may have left before the run existed, so an
    // explicit ask made meanwhile is queued rather than dropped.
    consultarAhoraRef.current = () => {
      if (enVuelo) otraVez = true;
      else void tick();
    };

    // Returning to the tab or the window is when a person looks again, often
    // after starting something in the terminal.
    const alCambiarVisibilidad = () => {
      if (document.hidden) cancelarTimer();
      else void tick();
    };
    const alEnfocar = () => void tick();
    document.addEventListener("visibilitychange", alCambiarVisibilidad);
    window.addEventListener("focus", alEnfocar);

    programar(corriendoRef.current ? POLL_CORRIENDO_MS : POLL_REPOSO_MS);

    return () => {
      vivo = false;
      cancelarTimer();
      controller.abort();
      consultarAhoraRef.current = () => {};
      document.removeEventListener("visibilitychange", alCambiarVisibilidad);
      window.removeEventListener("focus", alEnfocar);
    };
  }, [inicial.slug, router]);

  /* ---------------------------------------------------------- the clips --- */

  const plan = estado.plan;
  const opciones = plan?.opciones;
  const momentos = useMemo(() => plan?.momentos ?? [], [plan]);

  /**
   * Every moment of the plan, in its order, with its clip when the file is on
   * disk. Walking the plan and not the folder keeps a moment that has no clip
   * -- excluded, or not rendered yet -- on screen, where it can be included
   * again; `clipsEfectivos` is what keeps a leftover file out. Without a plan,
   * the clips on disk as they are.
   */
  const filas = useMemo<Fila[]>(() => {
    const efectivos = clipsEfectivos({ plan, montaje: estado.montaje, archivos: estado.clips });
    if (!plan) return efectivos.map((clip) => ({ numero: clip.numero, momento: clip.momento, clip }));
    const porNumero = new Map(efectivos.map((clip) => [clip.numero, clip]));
    return plan.momentos.map((momento, indice) => ({
      numero: indice + 1,
      momento,
      clip: porNumero.get(indice + 1) ?? null,
    }));
  }, [plan, estado.montaje, estado.clips]);

  const posicion = Math.max(
    0,
    filas.findIndex((f) => f.numero === seleccion),
  );
  const fila = filas[posicion] ?? null;

  const veredictoDe = useCallback(
    (f: Fila): Veredicto | null => (f.clip ? (decididos[f.clip.archivo] ?? null) : null),
    [decididos],
  );

  const incluidos = cuentaIncluidos(
    momentos.map((momento, indice) => ({ ...momento, incluido: ediciones[indice]?.incluido ?? momento.incluido })),
  );
  const { opciones: ajusteVideo, problemas } = opcionesDeEdicion(edicionVideo);

  const ir = useCallback(
    (numero: number) => {
      setSeleccion(numero);
      setNota("");
    },
    [],
  );

  const mover = useCallback(
    (delta: number) => {
      const destino = filas[Math.max(0, Math.min(filas.length - 1, posicion + delta))];
      if (destino) ir(destino.numero);
    },
    [filas, posicion, ir],
  );

  /* --------------------------------------------------------------- edits --- */

  const editarClip = (indice: number, cambio: EdicionClip) => {
    const original = momentos[indice];
    if (!original) return;
    setEdiciones((previas) => {
      const propuesta = { ...previas[indice], ...cambio };
      // Only what differs from the file is an edit: a title typed back to what
      // it was, or the speed set back to the saved one, leaves nothing pending.
      const limpia: EdicionClip = {};
      if (propuesta.titulo !== undefined && propuesta.titulo !== original.titulo) limpia.titulo = propuesta.titulo;
      if (propuesta.incluido !== undefined && propuesta.incluido !== (original.incluido !== false)) {
        limpia.incluido = propuesta.incluido;
      }
      if (propuesta.velocidad !== undefined && propuesta.velocidad !== (original.velocidad ?? null)) {
        limpia.velocidad = propuesta.velocidad;
      }
      if (propuesta.llamado !== undefined && propuesta.llamado !== (original.llamado ?? null)) limpia.llamado = propuesta.llamado;
      if (propuesta.marca_agua !== undefined && propuesta.marca_agua !== (original.marca_agua !== false)) {
        limpia.marca_agua = propuesta.marca_agua;
      }
      if (Object.keys(limpia).length === 0) {
        const { [indice]: _fuera, ...resto } = previas;
        return resto;
      }
      return { ...previas, [indice]: limpia };
    });
  };

  /*
   * Why no run can start right now, in the order the reasons matter.
   *
   * The sentence is the button's `title`, so hovering the disabled button
   * answers the question; the two words are a badge next to it, so the answer
   * is also visible without hovering.
   */
  const bloqueo: Bloqueo | null = estaCorriendo(estado)
      ? { porque: "Ya hay una corrida en marcha para este video.", aviso: null }
      : estado.planRoto
        ? { porque: "El plan de este video no se puede leer.", aviso: "plan ilegible" }
        : estado.fuente === null
          ? { porque: "No se sabe de qué video cortar.", aviso: "falta el video" }
          : !estado.fuenteExiste
            ? { porque: "El video original no está en esta máquina.", aviso: "falta el video" }
            : estado.ffmpeg && !estado.ffmpeg.conectada
              ? { porque: `ffmpeg no está conectado: ${estado.ffmpeg.detalle}`, aviso: "falta ffmpeg" }
              : null;
  const bloqueoTodos: Bloqueo | null =
    bloqueo ??
    (momentos.length > 0 && incluidos === 0
      ? { porque: "No quedó ningún momento tildado.", aviso: "ninguno tildado" }
      : null);

  /**
   * Saves some moments' edits and, optionally, the video's options.
   *
   * The returned `visto` is adopted at once, ref included, so the poll that
   * comes next compares against the file this save wrote. An edit typed while
   * the request was out is not the one that was saved, and it stays pending.
   */
  const guardar = async (indices: number[], conOpciones: AjusteOpciones | undefined): Promise<boolean> => {
    const enviadas = ediciones;
    const ajustes: AjusteMomento[] = indices.flatMap((indice) => {
      const edicion = enviadas[indice];
      return edicion ? [{ indice, ...edicion }] : [];
    });
    if (ajustes.length === 0 && conOpciones === undefined) return true;

    const visto = vistoRef.current;
    if (!plan || visto === null) {
      setFallo("Este video no tiene un plan que guardar.");
      return false;
    }
    const r = await fetch("/api/clips/plan", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        slug: estado.slug,
        visto,
        ajustes,
        ...(conOpciones !== undefined ? { opciones: conOpciones } : {}),
      }),
    });
    const json = (await r.json().catch((error: unknown) => ({ error: `Respuesta ilegible (${String(error)})` }))) as {
      error?: string;
      plan?: EstadoTrabajo["plan"];
      visto?: string | null;
    };
    if (!r.ok) {
      setFallo(json.error ?? `Error ${r.status}`);
      if (r.status === 409) setConflicto(true);
      return false;
    }
    if (json.visto) vistoRef.current = json.visto;
    setEstado((previo) => ({ ...previo, plan: json.plan ?? previo.plan, visto: json.visto ?? previo.visto }));
    setEdiciones((previas) => {
      const resto = { ...previas };
      for (const { indice } of ajustes) if (resto[indice] === enviadas[indice]) delete resto[indice];
      return resto;
    });
    if (conOpciones !== undefined) setEdicionVideo({});
    setConflicto(false);
    return true;
  };

  /**
   * Asks the engine for the clips of this video, or for one of them.
   *
   * `video` only travels when there is no plan yet: a plan already names its
   * source, and sending a path this screen guessed would be telling the engine
   * something it knows better.
   */
  const generar = async (numero: number | null): Promise<void> => {
    const r = await fetch("/api/clips/generar", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        slug: estado.slug,
        ...(numero !== null ? { numero } : {}),
        ...(plan === null && estado.fuente !== null ? { video: estado.fuente } : {}),
      }),
    });
    const json = (await r.json().catch((error: unknown) => ({ error: `Respuesta ilegible (${String(error)})` }))) as { jobId?: string; error?: string };
    if (!r.ok || !json.jobId) {
      setFallo(json.error ?? `Error ${r.status}`);
      return;
    }
    // The run exists -- its id came back -- so the screen says so now rather
    // than on the next poll, and the buttons lock instead of offering a
    // second run the server would refuse.
    const jobId = json.jobId;
    corriendoRef.current = true;
    setEstado((previo) => ({
      ...previo,
      jobCorriendo: { id: jobId, capacidad: "generar-clips", desde: new Date().toISOString(), numero },
    }));
    router.refresh();
    consultarAhoraRef.current();
  };

  /** Save, then render: one clip with `numero`, every clip with null. */
  const guardarYRehacer = async (numero: number | null) => {
    if (lanzando || (numero === null ? bloqueoTodos : bloqueo) !== null) return;
    if (numero === null && problemas.length > 0) return;
    setLanzando(true);
    setFallo(null);
    try {
      // One clip saves only its own edits; the whole video saves everything
      // pending, since every clip is about to be rendered anyway.
      const indices = numero !== null ? [numero - 1] : Object.keys(ediciones).map(Number);
      const conOpciones = numero === null && Object.keys(edicionVideo).length > 0 ? ajusteVideo : undefined;
      if (!(await guardar(indices, conOpciones))) return;
      await generar(numero);
    } catch (error) {
      setFallo(`No pude hablar con el panel: ${error instanceof Error ? error.message : String(error)}`);
    } finally {
      setLanzando(false);
    }
  };

  /* ------------------------------------------------------------ verdicts --- */

  const decidir = useCallback(
    async (veredicto: VeredictoClip) => {
      const clip = fila?.clip;
      if (!clip || decidiendo || !puedeDecidir) return;
      setDecidiendo(true);
      setFallo(null);
      try {
        const r = await fetch("/api/clips/decision", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ slug: estado.slug, archivo: clip.archivo, veredicto, nota }),
        });
        const json = (await r.json().catch((error: unknown) => ({ error: `Respuesta ilegible (${String(error)})` }))) as {
          error?: string;
          veredicto?: VeredictoClip;
          nota?: string;
          huella?: string;
        };
        if (!r.ok) {
          setFallo(json.error ?? `Error ${r.status}`);
          return;
        }
        setDecididos((previos) => ({
          ...previos,
          [clip.archivo]: {
            archivo: clip.archivo,
            veredicto: json.veredicto ?? veredicto,
            nota: json.nota ?? nota,
            antes: null,
            huella: json.huella ?? clip.montaje?.huella ?? null,
          },
        }));
        mover(1);
        setNota("");
      } catch (error) {
        setFallo(`No pude hablar con el panel: ${error instanceof Error ? error.message : String(error)}`);
      } finally {
        setDecidiendo(false);
      }
    },
    [fila, decidiendo, puedeDecidir, estado.slug, nota, mover],
  );

  useEffect(() => {
    const alTeclear = (e: KeyboardEvent) => {
      // A held key repeats, and a modifier means a browser or system shortcut:
      // neither is a verdict.
      if (e.repeat || e.ctrlKey || e.metaKey || e.altKey || e.shiftKey) return;
      const objetivo = e.target instanceof HTMLElement ? e.target : null;
      if (objetivo && (objetivo.isContentEditable || objetivo.closest(EN_CAMPO) !== null)) return;
      const tecla = e.key.toLowerCase();
      if (tecla === "k") void decidir("aprobado");
      else if (tecla === "j") void decidir("rechazado");
      else if (tecla === "l") mover(1);
      // With the player focused, the arrows seek inside the clip.
      else if (objetivo?.tagName === "VIDEO") return;
      else if (e.key === "ArrowRight") mover(1);
      else if (e.key === "ArrowLeft") mover(-1);
    };
    window.addEventListener("keydown", alTeclear);
    return () => window.removeEventListener("keydown", alTeclear);
  }, [decidir, mover]);

  /* -------------------------------------------------------------- screen --- */

  const conClip = filas.filter((f) => f.clip !== null);
  const aprobados = conClip.filter((f) => veredictoDe(f)?.veredicto === "aprobado").length;
  const rechazados = conClip.filter((f) => veredictoDe(f)?.veredicto === "rechazado").length;

  return (
    <div className="flex flex-col gap-5">
      <header className="mt-4 flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-2xl font-semibold tracking-tight">{estado.slug}</h1>
        {conClip.length > 0 && (
          <div className="flex flex-wrap items-center gap-2">
            <Badge tono="ok">{aprobados} aprobados</Badge>
            <Badge tono="falla">{rechazados} descartados</Badge>
            <Badge tono="neutro">{conClip.length - aprobados - rechazados} pendientes</Badge>
          </div>
        )}
        {/* Without a plan there is nothing to save first: this is the only
            way to start (or restart) the run that writes one. */}
        {plan === null && estado.planRoto === null && (
          <div className="flex flex-wrap items-center gap-2">
            {bloqueo?.aviso && <Badge tono="aviso">{bloqueo.aviso}</Badge>}
            <button
              type="button"
              onClick={() => void guardarYRehacer(null)}
              disabled={bloqueo !== null || lanzando}
              title={bloqueo?.porque}
              className="rounded-os-sm bg-os-accent px-4 py-2 text-[13px] font-medium text-os-on-accent transition-colors hover:bg-os-accent-hover disabled:cursor-not-allowed disabled:opacity-40"
            >
              {lanzando ? "Arrancando…" : "Hacer los clips"}
            </button>
          </div>
        )}
      </header>

      <Progreso progreso={estado.progreso} jobCorriendo={estado.jobCorriendo} />

      {!puedeDecidir && motivoSinDecidir !== null && conClip.length > 0 && (
        <Aviso>Los veredictos no se pueden guardar: {motivoSinDecidir}</Aviso>
      )}
      {conflicto && (
        <Aviso>
          El archivo cambió abajo mientras editabas.{" "}
          <button type="button" onClick={() => window.location.reload()} className="underline underline-offset-2">
            Recargar y perder los cambios
          </button>
          .
        </Aviso>
      )}
      {fallo && <Aviso>{fallo}</Aviso>}

      {estado.planRoto ? (
        <Vacio titulo="El plan de este video no se puede leer">
          <pre className="mt-2 max-h-64 overflow-auto text-[12px] leading-relaxed whitespace-pre-wrap text-os-danger">
            {estado.planRoto.detalle}
          </pre>
        </Vacio>
      ) : filas.length === 0 ? (
        plan === null ? (
          sinMomentos(estado.progreso) !== null ? (
            <Vacio titulo="La elección no encontró momentos">
              {sinMomentos(estado.progreso)} No es una falla: la vara de los criterios es la misma que la de{" "}
              <code>sacar-clips</code>, y se cambia ahí o en <code>brand/reglas.md</code>.
            </Vacio>
          ) : (
            <Vacio titulo="Todavía no hay momentos">Aparecen cuando corre «Hacer los clips».</Vacio>
          )
        ) : (
          <Vacio titulo="El plan no tiene momentos">Ningún momento de este video se sostiene solo.</Vacio>
        )
      ) : (
        fila && (
          <VistaClip
            slug={estado.slug}
            fila={fila}
            posicion={posicion}
            total={filas.length}
            edicion={ediciones[fila.numero - 1]}
            velocidadVideo={opciones?.velocidad ?? VELOCIDAD_POR_DEFECTO}
            llamados={estado.llamados}
            estadoRender={fila.momento ? estadoDelRender(fila.momento, opciones, fila.clip?.montaje) : "sin_datos"}
            rehaciendo={estado.jobCorriendo?.numero === fila.numero}
            veredicto={veredictoDe(fila)}
            nota={nota}
            sonido={sonido}
            puedeDecidir={puedeDecidir}
            decidiendo={decidiendo}
            bloqueo={bloqueo}
            lanzando={lanzando}
            haySiguiente={posicion < filas.length - 1}
            onSonido={setSonido}
            onEditar={(cambio) => editarClip(fila.numero - 1, cambio)}
            onGuardarYRehacer={() => void guardarYRehacer(fila.numero)}
            onNota={setNota}
            onDecidir={(veredicto) => void decidir(veredicto)}
            onSiguiente={() => mover(1)}
          />
        )
      )}

      {filas.length > 0 && (
        <ul className="grid gap-1.5 sm:grid-cols-2 lg:grid-cols-3">
          {filas.map((f) => {
            const veredicto = veredictoDe(f);
            const titulo = ediciones[f.numero - 1]?.titulo ?? f.momento?.titulo ?? f.clip?.archivo ?? "";
            const duracion = f.clip?.montaje?.duracion ?? null;
            return (
              <li key={f.numero}>
                <button
                  type="button"
                  onClick={() => ir(f.numero)}
                  onMouseDown={(e) => e.preventDefault()}
                  title={f.clip ? (veredicto?.veredicto ?? "pendiente") : "sin clip"}
                  className={`flex w-full items-center gap-2 rounded-os-sm border px-3 py-2 text-left text-[12px] transition-colors ${
                    fila?.numero === f.numero
                      ? "border-os-accent-soft bg-os-accent-dim"
                      : "border-os-line hover:border-os-line2"
                  } ${f.clip ? "" : "opacity-55"}`}
                >
                  {/* The verdict as a dot and not a word: the strip is a place
                      to jump from. The word is on the clip's card, and here on
                      hover. */}
                  <Punto tono={TONO_VEREDICTO[veredicto?.veredicto ?? "pendiente"]} />
                  <span className="tnum font-mono text-[10px] text-os-mut2">
                    {String(f.numero).padStart(2, "0")}
                  </span>
                  <span className="truncate text-os-txt">{titulo}</span>
                  <span className="tnum ml-auto shrink-0 font-mono text-[10px] text-os-mut2">
                    {f.clip ? (duracion !== null ? mmss(duracion) : "") : "sin clip"}
                  </span>
                </button>
              </li>
            );
          })}
        </ul>
      )}

      {plan !== null && (
        <ValoresVideo
          opciones={opciones}
          edicion={edicionVideo}
          incluidos={incluidos}
          abierto={valoresAbiertos}
          problemas={problemas}
          bloqueo={bloqueoTodos}
          lanzando={lanzando}
          onToggle={setValoresAbiertos}
          onCambio={(cambio) => setEdicionVideo((previa) => editarVideo(previa, cambio, opciones))}
          onGuardarYRehacer={() => void guardarYRehacer(null)}
        />
      )}
    </div>
  );
}

/**
 * Whether something is running on this video right now. Two sources because
 * each can be the only one that knows: the progress file is written by the
 * tool itself (also when it runs from a terminal), the job is what the panel
 * launched.
 */
function estaCorriendo(estado: EstadoTrabajo): boolean {
  return estado.jobCorriendo !== null || estado.progreso?.estado === "corriendo";
}

/**
 * The explanation a run left when the choice found nothing. That run writes no
 * plan, so without this the editor would say «Todavía no hay momentos» and an
 * answer would read as a run that never happened.
 */
function sinMomentos(progreso: EstadoTrabajo["progreso"]): string | null {
  if (progreso?.paso !== "elegir" || progreso.estado !== "termino" || progreso.total !== 0) return null;
  return progreso.detalle ?? "Ningún momento de este video se sostiene solo.";
}

function porArchivo(veredictos: Veredicto[]): Record<string, Veredicto> {
  return Object.fromEntries(veredictos.map((v) => [v.archivo, v]));
}

function Aviso({ children }: { children: React.ReactNode }) {
  return (
    <p className="rounded-os-sm border border-os-line bg-os-warn-dim px-3 py-2 text-[12px] leading-relaxed text-os-warn">
      {children}
    </p>
  );
}
