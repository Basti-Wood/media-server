"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import type { Book, EpubCFI, Location, NavItem, Rendition } from "epubjs";
import type Section from "epubjs/types/section";
import { Bookmark as BookmarkIcon, Trash2 } from "lucide-react";
import { api, message } from "../lib/api";
import type { Progress, Release, Source } from "../lib/types";
import { Fault, Loading } from "./common";
import { PageJump } from "./page-jump";
import type { Save } from "./playback";

const PAGE_CHARACTERS = 1500;
const FONT_SIZES = [85, 95, 105, 120, 140, 160];
const THEMES = {
  light: ["#fbfaf6", "#25282c", "#255783"],
  dark: ["#192637", "#e1e9f4", "#a9c5e1"],
  sepia: ["#f2e4c9", "#3d3021", "#745235"],
} as const;
type Theme = keyof typeof THEMES;
type Mark = { id: string; label: string; cfi: string };

function flatten(items: NavItem[]): NavItem[] {
  return items.flatMap((item) => [item, ...flatten(item.subitems ?? [])]);
}

async function pageTargets(book: Book, CFI: typeof EpubCFI): Promise<string[]> {
  const startsBySection = new Map<number, string[]>();
  const locations = book.locations as Book["locations"] & { pause: number };
  locations.pause = 8;
  for (const range of await locations.generate(PAGE_CHARACTERS)) {
    const cfi = new CFI(range);
    cfi.collapse(true);
    const starts = startsBySection.get(cfi.spinePos) ?? [];
    starts.push(cfi.toString());
    startsBySection.set(cfi.spinePos, starts);
  }
  const targets: string[] = [];
  book.spine.each((section: Section) => {
    if (!section.linear) return;
    // Include the start of every readable section, including image-only pages.
    targets.push(`epubcfi(${section.cfiBase}!/4)`, ...(startsBySection.get(section.index)?.slice(1) ?? []));
  });
  return targets;
}

function readingPosition(targets: string[], cfi: string, rendition: Rendition, viewport?: HTMLElement | null) {
  let low = 0;
  let high = targets.length;
  while (low < high) {
    const middle = Math.floor((low + high) / 2);
    if (rendition.epubcfi.compare(targets[middle], cfi) <= 0) low = middle + 1;
    else high = middle;
  }
  const next = targets[low];
  if (next && viewport) {
    // The start CFI describes the first word on screen, which may precede a page mark on the same line.
    const range = rendition.getRange(next);
    const node = range?.startContainer;
    const frame = node?.ownerDocument?.defaultView?.frameElement;
    if (range && frame) {
      if (range.collapsed && node?.nodeType === Node.TEXT_NODE && range.startOffset < (node.textContent?.length ?? 0)) {
        range.setEnd(node, range.startOffset + 1);
      }
      const bounds = node?.nodeType === Node.ELEMENT_NODE ? (node as Element).getBoundingClientRect() : range.getBoundingClientRect();
      const top = frame.getBoundingClientRect().top + bounds.top;
      if (bounds.height && Math.abs(top - viewport.getBoundingClientRect().top) <= 2) return { page: low + 1, cfi: next };
    }
  }
  return { page: Math.max(1, low), cfi };
}

export function BookReader({ source, release, progress, save }: { source: Source; release: Release; progress: Progress; save: Save }) {
  const target = useRef<HTMLDivElement>(null);
  const active = useRef<Rendition | null>(null);
  const cfi = useRef(progress.source_id === source.id ? progress.cfi : null);
  const pages = useRef<string[]>([]);
  const delayed = useRef<ReturnType<typeof setTimeout> | null>(null);
  const dirty = useRef(false);
  const pendingWrite = useRef(Promise.resolve());
  const [ready, setReady] = useState(false);
  const [fault, setFault] = useState("");
  const [indexFault, setIndexFault] = useState("");
  const [toc, setToc] = useState<NavItem[]>([]);
  const [font, setFont] = useState(105);
  const [theme, setTheme] = useState<Theme>("light");
  const [page, setPage] = useState(1);
  const [total, setTotal] = useState(0);
  const [marks, setMarks] = useState<Mark[]>([]);
  const markPath = "/releases/" + release.id + "/bookmarks";

  const flush = useCallback((keepalive = false) => {
    if (delayed.current) clearTimeout(delayed.current);
    delayed.current = null;
    if (cfi.current && dirty.current) {
      dirty.current = false;
      pendingWrite.current = save({ source_id: source.id, cfi: cfi.current }, keepalive);
    }
    return pendingWrite.current;
  }, [save, source.id]);

  useEffect(() => {
    const controller = new AbortController();
    let book: Book | undefined;
    async function open() {
      const [{ default: epub, EpubCFI }, response] = await Promise.all([
        import("epubjs"), fetch(source.url, { cache: "no-store", signal: controller.signal }),
      ]);
      if (!response.ok) throw new Error("Die EPUB-Datei konnte nicht geladen werden.");
      const bytes = await response.arrayBuffer();
      if (controller.signal.aborted || !target.current) return;
      book = epub(bytes);
      const rendition = book.renderTo(target.current, {
        width: "100%", height: "100%", manager: "continuous", flow: "scrolled",
        spread: "none", overflow: "auto", allowScriptedContent: false,
      } as Parameters<Book["renderTo"]>[1]);
      active.current = rendition;
      for (const [name, [background, color, link]] of Object.entries(THEMES)) {
        rendition.themes.register(name, {
          html: { background },
          body: { background, color, "line-height": "1.65", "font-family": "Georgia, serif",
            "box-sizing": "border-box", padding: "1.25em clamp(0.9em, 6vw, 3.2em)" },
          a: { color: link },
        });
      }
      rendition.themes.select("light");
      rendition.themes.fontSize("105%");
      function recordPosition(start: string) {
        const scrollport = target.current?.querySelector<HTMLElement>(".epub-container");
        const position = readingPosition(pages.current, start, rendition, scrollport);
        setPage(position.page);
        if (position.cfi === cfi.current) return;
        cfi.current = position.cfi;
        dirty.current = true;
        if (delayed.current) clearTimeout(delayed.current);
        delayed.current = setTimeout(flush, 450);
      }
      rendition.on("relocated", (position: Location) => {
        if (!controller.signal.aborted && position.start?.cfi) recordPosition(position.start.cfi);
      });
      await rendition.display(cfi.current ?? undefined).catch(() => rendition.display());
      if (controller.signal.aborted) return;
      const scrollport = target.current?.querySelector<HTMLElement>(".epub-container");
      if (scrollport) {
        scrollport.tabIndex = 0;
        scrollport.setAttribute("aria-label", "EPUB-Lesefläche");
      }
      setReady(true);
      void book.loaded.navigation.then((navigation) => {
        if (!controller.signal.aborted) setToc(flatten(navigation.toc));
      }).catch(() => undefined);
      try {
        const targets = await pageTargets(book, EpubCFI);
        if (controller.signal.aborted) return;
        pages.current = targets;
        setTotal(targets.length);
        if (cfi.current) recordPosition(cfi.current);
      } catch {
        if (!controller.signal.aborted) setIndexFault("Die Seitenzählung konnte für diese Datei nicht erstellt werden.");
      }
    }
    void open().catch((error) => { if (!controller.signal.aborted) setFault(message(error)); });
    const close = () => { void flush(true); };
    const hidden = () => { if (document.visibilityState === "hidden") close(); };
    window.addEventListener("pagehide", close);
    document.addEventListener("visibilitychange", hidden);
    return () => {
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
    api<Mark[]>(markPath, "GET", undefined, controller.signal).then(setMarks, (error) => {
      if (!controller.signal.aborted) setFault(message(error));
    });
    return () => controller.abort();
  }, [markPath]);

  function go(destination?: string) {
    if (destination) void active.current?.display(destination).catch((error) => setFault(message(error)));
  }

  async function addMark() {
    if (!cfi.current) return;
    const location = cfi.current;
    try {
      await flush();
      const mark = await api<Mark>(markPath, "POST", { cfi: location, label: "Lesezeichen " + (marks.length + 1) });
      setMarks((items) => [...items, mark]);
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
    {indexFault && <Fault text={indexFault} />}
    <div className="reader-tools">
      <PageJump page={page} total={total} onJump={(number) => go(pages.current[number - 1])} />
      <select aria-label="Inhaltsverzeichnis" defaultValue="" disabled={!ready || !toc.length} onChange={(event) => {
        go(event.currentTarget.value);
        event.currentTarget.value = "";
      }}>
        <option value="">Inhaltsverzeichnis</option>{toc.map((item, index) => <option value={item.href} key={item.id + index}>{item.label.trim()}</option>)}
      </select>
      <select aria-label="Lesethema" value={theme} disabled={!ready} onChange={(event) => {
        const selected = event.target.value as Theme;
        setTheme(selected);
        active.current?.themes.select(selected);
      }}>
        <option value="light">Hell</option><option value="dark">Dunkel</option><option value="sepia">Sepia</option>
      </select>
      <select aria-label="Schriftgröße" value={font} disabled={!ready} onChange={(event) => {
        setFont(Number(event.target.value)); active.current?.themes.fontSize(event.target.value + "%");
      }}>
        {FONT_SIZES.map((size) => <option key={size} value={size}>{size} %</option>)}
      </select>
      <button className="btn quiet" disabled={!ready} onClick={addMark}><BookmarkIcon size={17} /> Lesezeichen</button>
    </div>
    {!ready && !fault && <Loading label="Buch wird geöffnet" />}
    <div className={"book-surface theme-" + theme}><div className="book-viewport" ref={target} /></div>
    {marks.length > 0 && <div className="mark-list">{marks.map((mark) => <div key={mark.id}>
      <button className="btn quiet" onClick={() => go(mark.cfi)}><BookmarkIcon size={15} />{mark.label}</button>
      <button className="icon-btn" onClick={() => deleteMark(mark.id)} aria-label={mark.label + " entfernen"}><Trash2 size={15} /></button>
    </div>)}</div>}
  </div>;
}
