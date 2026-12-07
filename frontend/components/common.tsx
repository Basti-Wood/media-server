"use client";

import { AlertCircle, BookOpen, Clapperboard, Film, LibraryBig, Play, X } from "lucide-react";
import { useEffect, useRef, useState, type ReactNode } from "react";
import Link from "next/link";
import { kinds, type Kind, type Media } from "../lib/types";

export function Brand({ name }: { name: string }) {
  return <span className="brand"><span className="brand-mark"><Play size={16} fill="currentColor" /></span>{name}</span>;
}

export function Fault({ text }: { text: string }) {
  return <div role="alert" className="notice error"><AlertCircle size={18} /> <span>{text}</span></div>;
}

export function Loading({ label = "Inhalte werden geladen" }: { label?: string }) {
  return <div className="loading" role="status"><span className="spinner" />{label}</div>;
}

export function Empty({ title, text, action }: { title: string; text?: string; action?: ReactNode }) {
  return <div className="empty"><LibraryBig aria-hidden="true" size={27} /><h3>{title}</h3>
    {text && <p>{text}</p>}{action}</div>;
}

export function Poster({ item, lazy = true }: { item: { title: string; kind: Kind; cover: string | null }; lazy?: boolean }) {
  const [unavailable, setUnavailable] = useState<string | null>(null);
  const Icon = item.kind === "epub" ? BookOpen : ["manga", "manhwa", "manhua"].includes(item.kind) ? Clapperboard : Film;
  return <span className={"poster poster-" + item.kind}>
    {item.cover && unavailable !== item.cover ?
      // The API constrains hosted cover origins and authorizes private thumbnails.
      // eslint-disable-next-line @next/next/no-img-element
      <img src={item.cover} alt="" loading={lazy ? "lazy" : undefined} onError={() => setUnavailable(item.cover)} /> :
      <span className="poster-fallback" aria-hidden="true"><Icon size={34} strokeWidth={1.3} /></span>}
  </span>;
}

export function mediaPath(media: Pick<Media, "id">, release?: string | null) {
  return "/titel/" + media.id + (release ? "/" + release : "");
}

export function Card({ item, resume = false }: { item: Media; resume?: boolean }) {
  const position = item.resume?.progress;
  const percent = position?.seconds && position.duration ? Math.min(100, 100 * position.seconds / position.duration) : 0;
  return <Link className="media-card" href={mediaPath(item, resume ? item.next_release : null)}>
    <div className="card-cover">
      <Poster item={item} />
      {item.new_count > 0 && <span className="tag new-tag">NEU{item.new_count > 1 ? " · " + item.new_count : ""}</span>}
      <span className="card-play"><Play size={21} fill="currentColor" /></span>
      {percent > 0 && <progress className="cover-progress" aria-label="Wiedergabefortschritt" value={percent} max={100} />}
    </div>
    <div className="card-meta"><strong>{item.title}</strong><span>{kinds[item.kind]}{item.owned ? " · Eigener Upload" : ""}</span></div>
  </Link>;
}

export function Section({ title, items, resume, children }: { title: string; items?: Media[]; resume?: boolean; children?: ReactNode }) {
  return <section className="content-section"><div className="section-title"><h2>{title}</h2></div>
    {items?.length ? <div className="shelf">{items.map((item) => <Card key={item.id} item={item} resume={resume} />)}</div> : children}
  </section>;
}

export function Dialog({ title, children, close, busy = false }: {
  title: string; children: ReactNode; close: () => void; busy?: boolean;
}) {
  const dialog = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const element = dialog.current;
    element?.showModal();
    return () => { if (element?.open) element.close(); };
  }, []);
  return <dialog ref={dialog} className="dialog" aria-label={title} onCancel={(event) => {
    event.preventDefault();
    if (!busy) close();
  }}>
    <div className="dialog-top"><h2>{title}</h2>
      <button type="button" className="icon-btn" onClick={close} disabled={busy} aria-label="Schließen"><X size={21} /></button>
    </div>{children}
  </dialog>;
}
