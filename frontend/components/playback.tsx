"use client";

import { useCallback, useEffect, useRef, useState, type FormEvent } from "react";
import { Check, ExternalLink, RotateCcw } from "lucide-react";
import { api, ApiError, message } from "../lib/api";
import { videoKind, type Kind, type Progress, type Release, type Source } from "../lib/types";
import { Fault } from "./common";
import { BookReader } from "./book-reader";
import { MangaReader } from "./manga-reader";

type Patch = Partial<Omit<Progress, "revision" | "updated_at">>;
export type Save = (patch: Patch, keepalive?: boolean) => Promise<void>;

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

export function Playback({ release, kind, onSaved }: { release: Release; kind: Kind; onSaved: () => void }) {
  const sources = release.sources.filter((source) => source.enabled);
  const [selected, setSelected] = useState("");
  const [manual, setManual] = useState(false);
  const [saving, setSaving] = useState(false);
  const comic = kind === "manga" || kind === "manhwa" || kind === "manhua";
  const source = sources.find((candidate) => candidate.id === selected) ?? sources.find((candidate) =>
    candidate.kind !== "link" || candidate.inline_page || (comic && candidate.chapter_reader)
    || (videoKind(kind) && candidate.native_stream),
  ) ?? sources[0];
  const imageReader = comic && source?.chapter_reader;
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
      imageReader ? <MangaReader key={source.id} source={source} progress={progress} save={save} /> :
      source.kind === "upload" || source.kind === "stream" || (videoKind(kind) && source.native_stream) ? <VideoPlayer key={source.id} source={source} progress={progress} save={save} /> :
      source.kind === "embed" || source.inline_page ? <div className={source.inline_page ? "page-stage" : "video-stage"}><iframe
        key={source.id} src={source.url} title={source.inline_page ? "Quellseite · " + source.label : source.label + " Player"} allowFullScreen
        allow="autoplay; encrypted-media; fullscreen; picture-in-picture"
        sandbox="allow-scripts allow-same-origin allow-presentation"
        referrerPolicy="strict-origin-when-cross-origin"
      /></div> : <div className="play-link">
        <p>{source.label} ist als externer Link hinterlegt. Für die Wiedergabe hier brauchst du eine einbettbare Quelle.</p>
        <a className="btn primary" href={source.url} target="_blank" rel="noopener noreferrer"
          onClick={() => { if (source.id !== progress.source_id) void save({ source_id: source.id }); }}>
          Quelle öffnen <ExternalLink size={16} />
        </a>
      </div>)}
    {source && !imageReader && (source.provider === "doodstream" || source.inline_page) &&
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
      {kind !== "epub" && !imageReader && <button className="btn quiet" onClick={() => setManual(!manual)}>Fortschritt ändern</button>}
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
