"use client";

import { useCallback, useEffect, useRef, useState, type FormEvent } from "react";
import type { Book, NavItem, Rendition } from "epubjs";
import { Bookmark as BookmarkIcon, Check, ChevronLeft, ChevronRight, ExternalLink, RotateCcw, Trash2 } from "lucide-react";
import { api, ApiError, message } from "../lib/api";
import { videoKind, type Kind, type Progress, type Release, type Source } from "../lib/types";
import { Fault, Loading } from "./common";

type Patch = Partial<Omit<Progress, "revision" | "updated_at">>;
type Save = (patch: Patch, keepalive?: boolean) => Promise<void>;
type Mark = { id: string; label: string; cfi: string };

export function usePlaybackProgress(release: Release, onSaved?: () => void) {
  const [progress, setProgress] = useState(release.progress);
  const [fault, setFault] = useState("");
  const latest = useRef(release.progress);
  const inFlight = useRef(Promise.resolve());
  const onSavedRef = useRef(onSaved);
  onSavedRef.current = onSaved;
  useEffect(() => {
    if (release.progress.revision >= latest.current.revision) {
      latest.current = release.progress;
      setProgress(release.progress);
    }
  }, [release.progress]);

  const save = useCallback<Save>((fields, keepalive = false) => {
    const path = "/releases/" + release.id + "/progress";
    const next = inFlight.current.then(async () => {
      try {
        const updated = await api<Progress>(path, "PUT", { ...fields, revision: latest.current.revision }, undefined, keepalive);
        latest.current = updated;
        setProgress(updated);
        setFault("");
        if (typeof fields.finished === "boolean") onSavedRef.current?.();
      } catch (error) {
        setFault(message(error));
        if (error instanceof ApiError && error.status === 409) {
          const updated = await api<Progress>(path).catch(() => undefined);
          if (updated) {
            latest.current = updated;
            setProgress(updated);
          }
        }
      }
    });
    inFlight.current = next;
    return next;
  }, [release.id]);

  return { progress, save, fault };
}

function VideoPlayer({ source, progress, save }: { source: Source; progress: Progress; save: Save }) {
  const video = useRef<HTMLVideoElement>(null);
  const last = useRef(0);
  const initial = useRef(progress.source_id === source.id || !progress.source_id ? progress.seconds : null);
  const [fault, setFault] = useState("");
  const hls = new URL(source.url, "https://local.invalid").pathname.toLowerCase().endsWith(".m3u8");

  const savePosition = useCallback((
    finished?: boolean, keepalive?: boolean, element = video.current,
  ) => {
    if (!element || !Number.isFinite(element.duration) || (element.currentTime <= 0 && !finished)) return;
    if (Math.abs(element.currentTime - last.current) < 0.02 && !finished) return;
    last.current = element.currentTime;
    void save({
      source_id: source.id, seconds: element.currentTime, duration: element.duration,
      ...(finished ? { finished: true } : {}),
    }, keepalive);
  }, [save, source.id]);

  useEffect(() => {
    const element = video.current;
    if (!hls || !element || element.canPlayType("application/vnd.apple.mpegurl")) return;
    let disposed = false;
    let stream: { destroy(): void } | undefined;
    import("hls.js").then(({ default: Hls }) => {
      if (disposed) return;
      if (!Hls.isSupported()) {
        setFault("Dieser Browser unterstützt den bereitgestellten HLS-Stream nicht.");
        return;
      }
      const instance = new Hls({ enableWorker: false });
      stream = instance;
      instance.on(Hls.Events.ERROR, (_, event) => {
        if (event.fatal) setFault("Der Stream konnte nicht geladen werden. Prüfe Quelle und Freigabe.");
      });
      instance.loadSource(source.url);
      instance.attachMedia(element);
    }).catch(() => setFault("Der HLS-Player konnte nicht geladen werden."));
    return () => { disposed = true; stream?.destroy(); };
  }, [hls, source.url]);

  useEffect(() => {
    const element = video.current;
    const close = () => savePosition(undefined, true, element);
    const hidden = () => { if (document.visibilityState === "hidden") close(); };
    document.addEventListener("visibilitychange", hidden);
    window.addEventListener("pagehide", close);
    return () => {
      close();
      document.removeEventListener("visibilitychange", hidden);
      window.removeEventListener("pagehide", close);
    };
  }, [savePosition]);

  return <div className="video-stage">
    {fault && <Fault text={fault} />}
    <video
      ref={video} aria-label="Videoplayer" controls playsInline preload="metadata"
      src={hls ? undefined : source.url}
      onCanPlay={() => setFault("")}
      onLoadedMetadata={(event) => {
        const element = event.currentTarget;
        if (initial.current && initial.current < element.duration - 1) {
          element.currentTime = initial.current;
          last.current = initial.current;
        }
        initial.current = null;
      }}
      onTimeUpdate={(event) => {
        if (Math.abs(event.currentTarget.currentTime - last.current) >= 15) savePosition();
      }}
      onPause={() => savePosition()}
      onSeeked={() => savePosition()}
      onEnded={() => savePosition(true)}
      onError={() => setFault("Die Videodatei konnte nicht abgespielt werden. Prüfe das Format oder wähle eine andere Quelle.")}
    />
    {hls && <NativeHls video={video} source={source.url} />}
  </div>;
}

function NativeHls({ video, source }: { video: React.RefObject<HTMLVideoElement | null>; source: string }) {
  useEffect(() => {
    if (video.current?.canPlayType("application/vnd.apple.mpegurl")) video.current.src = source;
  }, [video, source]);
  return null;
}

function flatten(items: NavItem[]): NavItem[] {
  return items.flatMap((item) => [item, ...flatten(item.subitems ?? [])]);
}

function BookReader({ source, release, progress, save }: { source: Source; release: Release; progress: Progress; save: Save }) {
  const target = useRef<HTMLDivElement>(null);
  const active = useRef<Rendition | null>(null);
  const initial = useRef(progress.source_id === source.id ? progress.cfi : null);
  const location = useRef<string | null>(initial.current);
  const delayed = useRef<ReturnType<typeof setTimeout> | null>(null);
  const dirty = useRef(false);
  const pendingWrite = useRef(Promise.resolve());
  const [ready, setReady] = useState(false);
  const [fault, setFault] = useState("");
  const [toc, setToc] = useState<NavItem[]>([]);
  const [font, setFont] = useState(105);
  const [theme, setTheme] = useState("dark");
  const [flow, setFlow] = useState("paginated");
  const flowMode = useRef("paginated");
  const [marks, setMarks] = useState<Mark[]>([]);
  const path = "/releases/" + release.id + "/bookmarks";

  const flush = useCallback((keepalive = false) => {
    if (delayed.current) clearTimeout(delayed.current);
    delayed.current = null;
    if (location.current && dirty.current) {
      dirty.current = false;
      pendingWrite.current = save({ source_id: source.id, cfi: location.current }, keepalive);
    }
    return pendingWrite.current;
  }, [save, source.id]);

  useEffect(() => {
    let cancelled = false;
    let book: Book | undefined;
    const controller = new AbortController();
    async function open() {
      const [{ default: epub }, response] = await Promise.all([
        import("epubjs"), fetch(source.url, { cache: "no-store", signal: controller.signal }),
      ]);
      if (!response.ok) throw new Error("Die EPUB-Datei konnte nicht geladen werden.");
      const bytes = await response.arrayBuffer();
      if (cancelled || !target.current) return;
      book = epub(bytes);
      const rendition = book.renderTo(target.current, {
        width: "100%", height: "100%", spread: "none", allowScriptedContent: false,
      } as Parameters<Book["renderTo"]>[1]);
      active.current = rendition;
      rendition.themes.register("dark", { body: { background: "#152131", color: "#e1e9f4", "line-height": "1.65" }, a: { color: "#a9c5e1" } });
      rendition.themes.register("light", { body: { background: "#f8f6f1", color: "#25282c", "line-height": "1.65" } });
      rendition.themes.register("sepia", { body: { background: "#f2e4c9", color: "#3d3021", "line-height": "1.65" } });
      rendition.themes.select("dark");
      rendition.themes.fontSize("105%");
      rendition.on("relocated", (position: { start?: { cfi?: string } }) => {
        if (position.start?.cfi && position.start.cfi !== location.current) {
          location.current = position.start.cfi;
          dirty.current = true;
          if (flowMode.current === "paginated") {
            void flush();
          } else {
            if (delayed.current) clearTimeout(delayed.current);
            delayed.current = setTimeout(flush, 450);
          }
        }
      });
      await rendition.display(initial.current ?? undefined).catch(() => rendition.display());
      if (!cancelled) setReady(true);
      const navigation = await book.loaded.navigation;
      if (!cancelled) setToc(flatten(navigation.toc));
    }
    void open().catch((error) => { if (!cancelled) setFault(message(error)); });
    const close = () => { void flush(true); };
    const hidden = () => { if (document.visibilityState === "hidden") close(); };
    window.addEventListener("pagehide", close);
    document.addEventListener("visibilitychange", hidden);
    return () => {
      cancelled = true;
      controller.abort();
      close();
      active.current = null;
      book?.destroy();
      window.removeEventListener("pagehide", close);
      document.removeEventListener("visibilitychange", hidden);
    };
  }, [flush, source.url]);

  useEffect(() => {
    const controller = new AbortController();
    api<Mark[]>(path, "GET", undefined, controller.signal).then(setMarks, (error) => {
      if (!controller.signal.aborted) setFault(message(error));
    });
    return () => controller.abort();
  }, [path]);

  function go(target: string) {
    if (target) void active.current?.display(target).catch((error) => setFault(message(error)));
  }

  async function addMark() {
    const cfi = location.current;
    if (!cfi) return;
    try {
      await flush();
      const mark = await api<Mark>(path, "POST", { cfi, label: "Lesezeichen " + (marks.length + 1) });
      setMarks((items) => [mark, ...items]);
    } catch (error) { setFault(message(error)); }
  }

  async function deleteMark(id: string) {
    try {
      await api("/bookmarks/" + id, "DELETE");
      setMarks((items) => items.filter((item) => item.id !== id));
    } catch (error) { setFault(message(error)); }
  }

  return <div className="reader">
    {fault && <Fault text={fault} />}
    <div className="reader-tools">
      <select aria-label="Inhaltsverzeichnis" defaultValue="" disabled={!ready || !toc.length} onChange={(event) => go(event.target.value)}>
        <option value="">Inhaltsverzeichnis</option>{toc.map((item, index) => <option value={item.href} key={item.id + index}>{item.label.trim()}</option>)}
      </select>
      <select aria-label="Lesethema" value={theme} disabled={!ready} onChange={(event) => { setTheme(event.target.value); active.current?.themes.select(event.target.value); }}>
        <option value="dark">Dunkel</option><option value="light">Hell</option><option value="sepia">Sepia</option>
      </select>
      <select aria-label="Schriftgröße" value={font} disabled={!ready} onChange={(event) => {
        setFont(Number(event.target.value)); active.current?.themes.fontSize(event.target.value + "%");
      }}>
        {[85, 95, 105, 120, 140, 160].map((size) => <option key={size} value={size}>{size} %</option>)}
      </select>
      <select aria-label="Lesemodus" value={flow} disabled={!ready} onChange={(event) => {
        flowMode.current = event.target.value;
        setFlow(event.target.value);
        active.current?.flow(event.target.value);
      }}>
        <option value="paginated">Seiten</option><option value="scrolled-doc">Scrollen</option>
      </select>
      <button className="btn quiet" disabled={!ready} onClick={addMark}><BookmarkIcon size={17} /> Lesezeichen</button>
    </div>
    {!ready && !fault && <Loading label="Buch wird geöffnet" />}
    <div className={"book-viewport theme-" + theme} ref={target} />
    <div className="reader-pagination">
      <button className="btn" disabled={!ready} onClick={() => void active.current?.prev()}><ChevronLeft size={17} /> Zurück</button>
      <button className="btn" disabled={!ready} onClick={() => void active.current?.next()}>Weiter <ChevronRight size={17} /></button>
    </div>
    {marks.length > 0 && <div className="mark-list">{marks.map((mark) => <div key={mark.id}>
      <button className="btn quiet" onClick={() => go(mark.cfi)}><BookmarkIcon size={15} />{mark.label}</button>
      <button className="icon-btn" onClick={() => deleteMark(mark.id)} aria-label={mark.label + " entfernen"}><Trash2 size={15} /></button>
    </div>)}</div>}
  </div>;
}

export function Playback({ release, kind, onSaved }: { release: Release; kind: Kind; onSaved: () => void }) {
  const sources = release.sources.filter((source) => source.enabled);
  const [selected, setSelected] = useState("");
  const [manual, setManual] = useState(false);
  const [saving, setSaving] = useState(false);
  const source = sources.find((candidate) => candidate.id === selected) ?? sources[0];
  const { progress, save, fault } = usePlaybackProgress(release, onSaved);

  function saveManual(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const key = videoKind(kind) ? "seconds" : "page";
    setSaving(true);
    void save({ [key]: Number(form.get(key)), ...(source ? { source_id: source.id } : {}) }).finally(() => setSaving(false));
  }

  return <section className="play-shell">
    {sources.length > 1 && <label className="source-select">Quelle<select value={source.id} onChange={(event) => setSelected(event.target.value)}>
      {sources.map((item) => <option key={item.id} value={item.id}>{item.label}{item.language ? " · " + item.language : ""}</option>)}
    </select></label>}
    {source && (kind === "epub" && source.kind === "upload" ? <BookReader key={source.id} source={source} release={release} progress={progress} save={save} /> :
      source.kind === "upload" || source.kind === "stream" ? <VideoPlayer key={source.id} source={source} progress={progress} save={save} /> :
      source.kind === "embed" || source.inline_page ? <div className={source.inline_page ? "page-stage" : "video-stage"}><iframe
        key={source.id} src={source.url} title={source.inline_page ? "Quellseite · " + source.label : source.label + " Player"} allowFullScreen
        allow="autoplay; encrypted-media; fullscreen; picture-in-picture"
        sandbox="allow-scripts allow-same-origin allow-presentation"
        referrerPolicy="strict-origin-when-cross-origin"
      /></div> : <div className="play-link">
        <p>Öffne {source.label} im Browser. Deinen Fortschritt speicherst du hier.</p>
        <a className="btn primary" href={source.url} target="_blank" rel="noopener noreferrer"
          onClick={() => { if (source.id !== progress.source_id) void save({ source_id: source.id }); }}>
          Quelle öffnen <ExternalLink size={16} />
        </a>
      </div>)}
    {(source?.provider === "doodstream" || source?.inline_page) &&
      <a className="btn quiet" href={source.url} target="_blank" rel="noopener noreferrer">
        {source.inline_page ? "Quelle in neuem Tab öffnen" : "DoodStream-Player öffnen"} <ExternalLink size={16} />
      </a>}
    {!source && <p className="muted">Für dieses Release steht noch keine Quelle bereit.</p>}
    {fault && <Fault text={fault} />}
    <div className="actions player-actions">
      <button className="btn" disabled={saving} onClick={() => {
        setSaving(true);
        void save({ finished: !progress.finished, ...(source ? { source_id: source.id } : {}) }).finally(() => setSaving(false));
      }}><Check size={17} />{progress.finished ? "Als offen markieren" : videoKind(kind) ? "Als gesehen markieren" : "Als gelesen markieren"}</button>
      {kind !== "epub" && <button className="btn quiet" onClick={() => setManual(!manual)}>Fortschritt ändern</button>}
      {(progress.seconds != null || progress.cfi || progress.page != null) &&
        <button className="btn quiet" onClick={() => void save({ seconds: null, duration: null, page: null, cfi: null, finished: false })}><RotateCcw size={15} /> Position zurücksetzen</button>}
    </div>
    {manual && <form className="manual-progress" onSubmit={saveManual}>
      {videoKind(kind) ? <label>Position in Sekunden<input type="number" min={0} step="any" name="seconds" defaultValue={progress.seconds ?? 0} required /></label> :
        <label>Seite<input type="number" min={0} name="page" defaultValue={progress.page ?? 0} required /></label>}
      <button type="submit" className="btn primary" disabled={saving}>Speichern</button>
    </form>}
  </section>;
}
