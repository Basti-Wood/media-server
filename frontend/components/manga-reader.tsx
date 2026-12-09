"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { useRemote } from "../lib/api";
import type { Progress, Source } from "../lib/types";
import { Fault, Loading } from "./common";
import { PageJump } from "./page-jump";
import type { Save } from "./playback";

type ChapterPages = { pages: string[]; groups: { name: string; url: string }[] };

function MangaPage({ url, number }: { url: string; number: number }) {
  const [failed, setFailed] = useState(false);
  const [retry, setRetry] = useState(0);
  return <figure className="manga-page">
    {failed ? <div className="manga-page-error">
      <p>Seite {number} konnte nicht geladen werden.</p>
      <button className="btn" type="button" onClick={() => { setRetry((value) => value + 1); setFailed(false); }}>Erneut laden</button>
    </div> :
      // These authenticated URLs serve images from the MangaDex catalogue.
      // eslint-disable-next-line @next/next/no-img-element
      <img src={retry ? `${url}?retry=${retry}` : url} alt={`Seite ${number}`} loading="lazy" decoding="async" onError={() => setFailed(true)} />}
  </figure>;
}

function MangaPages({ chapter, source, progress, save }: { chapter: ChapterPages; source: Source; progress: Progress; save: Save }) {
  const viewport = useRef<HTMLDivElement>(null);
  const strip = useRef<HTMLDivElement>(null);
  const total = chapter.pages.length;
  const previous = progress.source_id === source.id ? progress.page : null;
  const [page, setPage] = useState(() => Math.min(total, Math.max(1, previous ?? 1)));
  const current = useRef(page);
  const saved = useRef(previous);
  const delayed = useRef<ReturnType<typeof setTimeout> | null>(null);

  const flush = useCallback((keepalive = false) => {
    if (delayed.current) clearTimeout(delayed.current);
    delayed.current = null;
    if (saved.current === current.current) return;
    saved.current = current.current;
    void save({ source_id: source.id, page: current.current }, keepalive);
  }, [save, source.id]);

  function scrollTo(number: number) {
    const sheet = strip.current?.children[number - 1] as HTMLElement | undefined;
    if (viewport.current && sheet) viewport.current.scrollTop = sheet.offsetTop;
  }

  function moved(number: number) {
    if (number === current.current) return;
    current.current = number;
    setPage(number);
    if (delayed.current) clearTimeout(delayed.current);
    delayed.current = setTimeout(flush, 450);
  }

  function scrolled() {
    if (!viewport.current || !strip.current) return;
    const children = strip.current.children;
    const offset = viewport.current.scrollTop + 1;
    let first = 0;
    let last = children.length;
    while (first < last) {
      const middle = Math.floor((first + last) / 2);
      if ((children[middle] as HTMLElement).offsetTop <= offset) first = middle + 1;
      else last = middle;
    }
    moved(Math.max(1, first));
  }

  useEffect(() => {
    scrollTo(current.current);
    flush();
    const close = () => flush(true);
    const hidden = () => { if (document.visibilityState === "hidden") close(); };
    window.addEventListener("pagehide", close);
    document.addEventListener("visibilitychange", hidden);
    return () => {
      close();
      window.removeEventListener("pagehide", close);
      document.removeEventListener("visibilitychange", hidden);
    };
  }, [flush]);

  return <div className="reader">
    <div className="reader-tools">
      <PageJump page={page} total={total} onJump={scrollTo} />
      <div className="reader-credits">
        <a href="https://mangadex.org/" target="_blank" rel="noopener noreferrer">MangaDex</a>
        {chapter.groups.map((group) => <span key={group.url}> · <a href={group.url} target="_blank" rel="noopener noreferrer">{group.name}</a></span>)}
      </div>
    </div>
    <div className="manga-viewport" ref={viewport} onScroll={scrolled} aria-label="Manga-Lesefläche" tabIndex={0}>
      <div className="manga-strip" ref={strip}>
        {chapter.pages.map((url, index) => <MangaPage key={url} url={url} number={index + 1} />)}
      </div>
    </div>
  </div>;
}

export function MangaReader({ source, progress, save }: { source: Source; progress: Progress; save: Save }) {
  const [revision, setRevision] = useState(0);
  const result = useRemote<ChapterPages>(`/sources/${source.id}/manga/pages`, revision);
  if (result.error) return <>
    <Fault text={result.error} /><button className="btn" type="button" onClick={() => setRevision((value) => value + 1)}>Kapitel erneut laden</button>
  </>;
  if (!result.value) return <Loading label="Kapitelbilder werden geladen" />;
  return <MangaPages chapter={result.value} source={source} progress={progress} save={save} />;
}
