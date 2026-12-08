"use client";

import { useEffect, useState, type FormEvent } from "react";
import Link from "next/link";
import { ArrowLeft, Check, ChevronLeft, ChevronRight, ExternalLink, FileVideo, FolderOpen, Heart, ImagePlus, Link2, Pencil, Play, Plus, RefreshCw, Trash2 } from "lucide-react";
import { api, message, useRemote } from "../lib/api";
import { kinds, releaseLabel, statuses, videoKind, type Account, type Details, type LibraryStatus, type Release, type ReleaseTemplate } from "../lib/types";
import { Dialog, Empty, Fault, Loading, mediaPath, Poster } from "./common";
import { MediaForm, ReleaseForm, SourceForm } from "./forms";
import { DoodStreamImport, type DoodStreamBinding } from "./doodstream";
import { Playback } from "./playback";
import { CoverForm, TemplateForm, TitleLinkForm } from "./automatic-source";

export function MediaDetail({ id, releaseId, account, doodstreamAvailable, changed }: {
  id: string; releaseId?: string; account: Account; doodstreamAvailable: boolean; changed: () => void;
}) {
  const [revision, setRevision] = useState(0);
  const [mode, setMode] = useState<"release" | "source" | "edit" | "notes" | "doodstream" | "title-link" | "template" | "cover" | null>(null);
  const [sourceRelease, setSourceRelease] = useState("");
  const [fault, setFault] = useState("");
  const [busy, setBusy] = useState(false);
  const [remove, setRemove] = useState<{ id: string; name: string } | null>(null);
  const result = useRemote<Details>("/media/" + id, revision);
  const media = result.value;
  const canBind = doodstreamAvailable && media?.editable && videoKind(media.kind);
  const binding = useRemote<DoodStreamBinding | null>(canBind ? "/admin/doodstream/bindings/" + id : null, revision);
  const folderId = binding.value?.folder_id;
  const lastSync = binding.value?.last_synced_at;
  const syncError = binding.value?.sync_error;

  const supportsLinks = media?.editable && media.kind !== "epub" && media.kind !== "film";
  const canTemplate = supportsLinks && account.role === "admin";
  const currentTemplate = useRemote<ReleaseTemplate | null>(
    canTemplate ? "/media/" + id + "/release-template" : null, revision,
  );
  const template = currentTemplate.value;
  const feeds = media?.title_feeds ?? [];
  const hasSchedule = feeds.some((feed) => feed.name === "TVmaze");
  const background = Boolean(folderId || template?.active || feeds.length);
  const templateDue = template?.active && !template.error && template.next_check_at <= Date.now() / 1000;
  const pending = Boolean(
    (folderId && !lastSync && !syncError)
    || templateDue
    || feeds.some((feed) => !feed.checked_at && !feed.error),
  );

  useEffect(() => {
    if (!background || releaseId) return;
    const interval = pending ? 3_000 : 30_000;
    const timer = window.setInterval(() => setRevision((value) => value + 1), interval);
    return () => window.clearInterval(timer);
  }, [background, pending, releaseId]);

  function refresh() {
    setRevision((value) => value + 1);
    changed();
  }

  async function updateLibrary(values: Partial<{ status: LibraryStatus; favorite: boolean; notes: string }>) {
    if (!media) return;
    setBusy(true);
    setFault("");
    try {
      await api("/media/" + id + "/library", "PUT", {
        status: media.status || "planned", favorite: media.favorite, notes: media.notes, ...values,
      });
      setMode(null);
      refresh();
    } catch (error) {
      setFault(message(error));
    } finally { setBusy(false); }
  }

  async function deleteSource() {
    if (!remove) return;
    setBusy(true);
    setFault("");
    try {
      await api("/sources/" + remove.id, "DELETE");
      setRemove(null);
      refresh();
    } catch (error) { setFault(message(error)); }
    finally { setBusy(false); }
  }

  async function checkTemplate() {
    setBusy(true);
    setFault("");
    try {
      await api("/media/" + id + "/release-template/check", "POST");
      refresh();
    } catch (error) { setFault(message(error)); }
    finally { setBusy(false); }
  }

  if (result.error) return <Fault text={result.error} />;
  if (!media) return <Loading />;
  const selected = media.releases.find((release) => release.id === releaseId);
  const available = media.releases.filter((release) => release.sources.some((source) => source.enabled));
  const index = selected ? available.findIndex((release) => release.id === selected.id) : -1;
  const previous = index > 0 ? available[index - 1] : undefined;
  const next = index >= 0 ? available[index + 1] : undefined;

  function chooseSource(release: Release) {
    setSourceRelease(release.id);
    setMode("source");
  }

  return <>
    <Link className="back-link" href={selected ? mediaPath(media) : "/bibliothek"}><ArrowLeft size={16} />{selected ? "Zum Titel" : "Zur Bibliothek"}</Link>
    {selected ? <>
      <header className="page-heading playback-heading"><div><h1>{media.title}</h1>
        <p>{releaseLabel(media.kind, selected)}{selected.title && media.kind !== "epub" && media.kind !== "film" ? " · " + selected.title : ""}</p></div>
        <div className="actions">
          {previous && <Link className="btn quiet" aria-label="Vorherige Folge oder vorheriges Kapitel" href={mediaPath(media, previous.id)}><ChevronLeft size={19} /></Link>}
          {next && <Link className="btn quiet" aria-label="Nächste Folge oder nächstes Kapitel" href={mediaPath(media, next.id)}><ChevronRight size={19} /></Link>}
        </div>
      </header>
      <Playback key={selected.id} release={selected} kind={media.kind} onSaved={refresh} />
    </> : <>
      {releaseId && <Fault text="Diese Folge oder dieses Kapitel ist nicht mehr verfügbar." />}
      <section className="detail-hero">
        <Poster item={media} lazy={false} />
        <div>
          <div className="tag-row"><span className="tag">{kinds[media.kind]}</span>
            {media.new_count > 0 && <span className="tag new-tag">NEU · {media.new_count}</span>}
            {media.owned && <span className="tag"><FileVideo size={14} /> Eigener Upload</span>}
          </div>
          <h1>{media.title}</h1>
          {media.author && <p className="byline">{media.author}</p>}
          {media.description && <p className="description">{media.description}</p>}
          <div className="actions">
            {(media.next_release || available[0]) &&
              <Link className="btn primary" href={mediaPath(media, media.next_release || available[0].id)}><Play size={16} fill="currentColor" />
                {media.resume ? "Weitermachen" : videoKind(media.kind) ? "Jetzt öffnen" : "Lesen"}
              </Link>}
            {!media.status ? <button className="btn" disabled={busy} onClick={() => updateLibrary({ status: "planned" })}><Plus size={17} /> Zur Bibliothek</button> :
              <label className="inline-select"><span className="sr-only">Bibliotheksstatus</span><select value={media.status} disabled={busy}
                onChange={(event) => updateLibrary({ status: event.target.value as LibraryStatus })}>
                {Object.entries(statuses).map(([key, title]) => <option key={key} value={key}>{title}</option>)}
              </select></label>}
            <button type="button" className={"icon-btn " + (media.favorite ? "active" : "")}
              disabled={busy} aria-label={media.favorite ? "Aus Favoriten entfernen" : "Zu Favoriten hinzufügen"}
              aria-pressed={media.favorite} onClick={() => updateLibrary({ favorite: !media.favorite })}>
              <Heart size={20} fill={media.favorite ? "currentColor" : "none"} />
            </button>
            {media.status && <button className="btn quiet" onClick={() => setMode("notes")}>Notizen</button>}
            {media.editable && <button className="btn quiet" onClick={() => setMode("edit")}><Pencil size={15} /> Bearbeiten</button>}
            {media.editable && <button className="btn quiet" onClick={() => setMode("cover")}><ImagePlus size={16} /> Eigenes Cover</button>}
            {supportsLinks && <button className="btn quiet" onClick={() => setMode("title-link")}><Link2 size={16} /> Titelseite verbinden</button>}
            {canTemplate && <button className="btn quiet" onClick={() => setMode("template")}><Link2 size={16} /> URL-Vorlage</button>}
            {canBind && <button className="btn quiet" onClick={() => setMode("doodstream")}>
              <FolderOpen size={16} /> {folderId ? "DoodStream-Ordner ändern" : "DoodStream-Ordner verbinden"}
            </button>}
          </div>
        </div>
      </section>
      {fault && <Fault text={fault} />}
      {feeds.map((feed) => <div className="notice" role="status" key={feed.name}>
        <Link2 size={17} /><span><a href={feed.url} target="_blank" rel="noopener noreferrer">{feed.name}</a> · {feed.error ??
          (feed.checked_at ? "Zuletzt geprüft " + new Date(feed.checked_at * 1000).toLocaleString("de-DE") : "Abgleich angefordert")}</span>
      </div>)}
      {template && <div className="notice" role="status">
        <Link2 size={17} /><span>URL-Vorlage · {template.active ?
          (template.error ?? (templateDue ? "Prüfung eingeplant" : "Täglich um " + template.daily_time + " Uhr in Luxemburg")) : "Pausiert"}
          {template.active && !template.error && !templateDue && template.last_checked_at != null &&
            ` · Nächster Eintrag ${videoKind(media.kind) ? `Staffel ${template.next_season}, Folge` : "Kapitel"} ${template.next_number}`}</span>
        {template.active && <button type="button" className="btn quiet push-right" onClick={checkTemplate} disabled={busy || templateDue}>
          <RefreshCw size={15} />Jetzt prüfen
        </button>}
      </div>}
      {binding.value && <div className="notice" role="status">
        <FolderOpen size={17} />
        <span>DoodStream · {binding.value.folder_name}{syncError ? " · " + syncError :
          lastSync ? " · Zuletzt geprüft " + new Date(lastSync * 1000).toLocaleString("de-DE") : " · Abgleich angefordert"}</span>
      </div>}
      <section className="content-section">
        <div className="section-title split"><h2>{media.kind === "epub" ? "Buch" : videoKind(media.kind) ? "Folgen" : "Kapitel"}</h2>
          {media.editable && media.kind !== "epub" &&
            <button className="btn" onClick={() => setMode("release")}><Plus size={17} />{videoKind(media.kind) ? "Folge hinzufügen" : "Kapitel hinzufügen"}</button>}
        </div>
        {!media.releases.length && <Empty title={videoKind(media.kind) ? "Hier sind noch keine Folgen" : "Hier sind noch keine Kapitel"} />}
        <div className="release-list">{media.releases.map((release) => {
          const enabled = release.sources.filter((source) => source.enabled);
          return <article className="release-row" key={release.id}>
            <div className="release-summary">
              {enabled.length > 0 ? <Link className="icon-btn play-button" aria-label={releaseLabel(media.kind, release) + " öffnen"} href={mediaPath(media, release.id)}><Play size={18} fill="currentColor" /></Link> :
                <div className="icon-btn disabled"><ExternalLink size={17} /></div>}
              <div><h3>{releaseLabel(media.kind, release)}</h3>
                {release.title && media.kind !== "epub" && media.kind !== "film" && <p>{release.title}</p>}
                {release.progress.finished ? <span className="small-status"><Check size={14} /> Abgeschlossen</span> :
                  release.available_at === null && <span className="small-status">{release.announced_at
                    ? (hasSchedule ? "Sendetermin · " : "Angekündigt · ") + new Date(release.announced_at * 1000).toLocaleString("de-DE",
                      hasSchedule ? { dateStyle: "medium" } : { dateStyle: "medium", timeStyle: "short" })
                    : "Quelle ausstehend"}</span>}
              </div>
              {media.editable && media.kind !== "epub" && <button className="btn quiet push-right" onClick={() => chooseSource(release)}><Plus size={16} /> Quelle</button>}
            </div>
            {release.sources.length > 0 && <div className="source-list">
              {release.sources.map((source) => <span className={"source-pill" + (source.enabled ? "" : " inactive")} key={source.id}>
                {source.kind === "upload" ? <FileVideo size={13} /> : <ExternalLink size={13} />}
                {source.label}{source.language ? " · " + source.language : ""}{source.enabled ? "" : " · Deaktiviert"}
                {media.editable && media.kind !== "epub" &&
                  <button type="button" className="bare-icon" aria-label={source.label + " entfernen"} onClick={() => setRemove({ id: source.id, name: source.label })}><Trash2 size={13} /></button>}
              </span>)}
            </div>}
          </article>;
        })}</div>
      </section>
    </>}
    {mode === "edit" && <MediaForm current={media} isAdmin={account.role === "admin"} close={() => setMode(null)}
      saved={() => { setMode(null); refresh(); }} />}
    {mode === "release" && <ReleaseForm media={media} close={() => setMode(null)} saved={(release) => {
      refresh();
      setSourceRelease(release);
      setMode("source");
    }} />}
    {mode === "source" && <SourceForm kind={media.kind} release={sourceRelease} close={() => { setMode(null); refresh(); }}
      saved={() => { setMode(null); refresh(); }} />}
    {mode === "cover" && <CoverForm mediaId={id} close={() => setMode(null)} saved={() => { setMode(null); refresh(); }} />}
    {mode === "title-link" && <TitleLinkForm media={media} close={() => setMode(null)} saved={() => { setMode(null); refresh(); }} />}
    {mode === "template" && canTemplate && <TemplateForm media={media} current={template}
      close={() => setMode(null)} saved={() => { setMode(null); refresh(); }} />}
    {mode === "doodstream" && canBind && <DoodStreamImport media={media} binding={binding.value}
      close={() => setMode(null)} saved={() => { setMode(null); refresh(); }} />}
    {mode === "notes" && <Dialog title="Persönliche Notizen" busy={busy} close={() => setMode(null)}>
      <form className="dialog-form" onSubmit={(event: FormEvent<HTMLFormElement>) => {
        event.preventDefault();
        void updateLibrary({ notes: String(new FormData(event.currentTarget).get("notes")) });
      }}>
        {fault && <Fault text={fault} />}
        <label>Notizen<textarea name="notes" rows={6} defaultValue={media.notes} maxLength={4000} /></label>
        <button type="submit" className="btn primary" disabled={busy}>Notizen speichern</button>
      </form>
    </Dialog>}
    {remove && <Dialog title="Quelle entfernen" close={() => setRemove(null)} busy={busy}>
      <div className="dialog-form">
        {fault && <Fault text={fault} />}
        <p>„{remove.name}“ aus dieser Folge oder diesem Kapitel entfernen?</p>
        <button className="btn danger" onClick={deleteSource} disabled={busy}>Quelle entfernen</button>
      </div>
    </Dialog>}
  </>;
}
