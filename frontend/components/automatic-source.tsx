"use client";

import { useRef, useState, type FormEvent } from "react";
import { api, message, upload } from "../lib/api";
import { languages, videoKind, type Media, type ReleaseTemplate } from "../lib/types";
import { Dialog, Fault } from "./common";

type DialogActions = { close: () => void; saved: () => void };
type TemplatePreview = { url: string; status: "found" | "missing" | "error"; error: string | null };

export function TitleLinkForm({ media, close, saved }: {
  media?: Media; close: () => void; saved: (id: string) => void;
}) {
  const [url, setUrl] = useState("");
  const [busy, setBusy] = useState(false);
  const [fault, setFault] = useState("");
  const manga = media ? !videoKind(media.kind) : /^https:\/\/(?:www\.)?mangadex\.org\//i.test(url);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    setBusy(true);
    setFault("");
    try {
      const result = await api<{ id: string }>("/title-links", "POST", {
        url: form.get("url"),
        media_id: media?.id,
        language: manga ? form.get("language") : undefined,
      });
      saved(result.id);
    } catch (error) { setFault(message(error)); }
    finally { setBusy(false); }
  }

  return <Dialog title={media ? "Titelseite verbinden" : "Per Titellink hinzufügen"} close={close} busy={busy}>
    <form className="dialog-form" onSubmit={submit}>
      {fault && <Fault text={fault} />}
      <label>Titellink<input name="url" type="url" value={url} onChange={(event) => setUrl(event.target.value)} required maxLength={1800} autoFocus /></label>
      <p className="field-note">MangaDex liefert Kapitel mit Leselinks. TVmaze liefert Folgen und Sendetermine.</p>
      {manga && <label>Kapitelsprache<select name="language" defaultValue={media?.language ?? "en"}>
        {languages.map(([id, name]) => <option key={id} value={id}>{name}</option>)}
      </select></label>}
      <button className="btn primary" type="submit" disabled={busy}>{busy ? "Wird verbunden …" : media ? "Titelseite verbinden" : "Titel importieren"}</button>
    </form>
  </Dialog>;
}

export function TemplateForm({ media, current, close, saved }: DialogActions & {
  media: Media; current?: ReleaseTemplate | null;
}) {
  const formRef = useRef<HTMLFormElement>(null);
  const [busy, setBusy] = useState<"save" | "preview" | null>(null);
  const [fault, setFault] = useState("");
  const [preview, setPreview] = useState<TemplatePreview | null>(null);
  const series = videoKind(media.kind);
  const example = series ? "https://video.example.com/serie/staffel-{season}/folge-{folge}" :
    "https://comics.example.com/titel/chapter-{chapter}";
  const endpoint = "/media/" + media.id + "/release-template";

  function values(element: HTMLFormElement) {
    const form = new FormData(element);
    return {
      pattern: form.get("pattern"),
      daily_time: form.get("daily_time"),
      start_season: series ? Number(form.get("start_season")) : 1,
      start_number: Number(form.get("start_number")),
      active: form.has("active"),
    };
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const payload = values(event.currentTarget);
    setBusy("save");
    setFault("");
    try {
      await api(endpoint, "PUT", payload);
      saved();
    } catch (error) { setFault(message(error)); }
    finally { setBusy(null); }
  }

  async function check() {
    if (!formRef.current?.reportValidity()) return;
    const payload = values(formRef.current);
    setBusy("preview");
    setFault("");
    setPreview(null);
    try { setPreview(await api<TemplatePreview>(endpoint + "/preview", "POST", payload)); }
    catch (error) { setFault(message(error)); }
    finally { setBusy(null); }
  }

  return <Dialog title="Automatische URL-Vorlage" close={close} busy={busy !== null}>
    <form className="dialog-form" ref={formRef} onSubmit={submit} onChange={() => { setPreview(null); setFault(""); }}>
      {fault && <Fault text={fault} />}
      <label>URL-Vorlage<input name="pattern" defaultValue={current?.pattern} placeholder={example} maxLength={1800} disabled={busy !== null} required autoFocus /></label>
      <p className="field-note">Verwende {series ? "{folge} und optional {season}" : "{chapter}"} im Pfad oder in einem URL-Parameter einer freigegebenen HTTPS-Quelle.
        {" "}{series ? "{folge:02d}" : "{chapter:02d}"} erzeugt führende Nullen wie 01.</p>
      <div className="form-grid">
        {series && <label>Erste Staffel<input type="number" name="start_season" min={0} max={999} defaultValue={current?.start_season ?? 1} disabled={busy !== null} required /></label>}
        <label>{series ? "Erste Folge" : "Erstes Kapitel"}<input name="start_number" type="number" min={0} max={999999} defaultValue={current?.start_number ?? 1} disabled={busy !== null} required /></label>
      </div>
      <label>Tägliche Uhrzeit in Luxemburg<input name="daily_time" type="time" defaultValue={current?.daily_time ?? "08:00"} disabled={busy !== null} required /></label>
      <label className="toggle"><input name="active" type="checkbox" defaultChecked={current?.active ?? true} disabled={busy !== null} /> Automatischer Abgleich aktiv</label>
      {preview && <div role="status" className={"notice template-preview" + (preview.status === "found" ? " success" : " error")}>
        <div><strong>{preview.status === "found" ? "Erste Seite erreichbar" : preview.error ?? "An der Startnummer fehlt eine Seite (HTTP 404 oder 410)."}</strong>
          <code>{preview.url}</code></div>
      </div>}
      <div className="actions">
        <button className="btn primary" type="submit" disabled={busy !== null}>{busy === "save" ? "Wird gespeichert …" : "Vorlage speichern"}</button>
        <button type="button" className="btn" onClick={check} disabled={busy !== null}>{busy === "preview" ? "Wird geprüft …" : "Erste URL prüfen"}</button>
      </div>
    </form>
  </Dialog>;
}

export function CoverForm({ mediaId, close, saved }: DialogActions & { mediaId: string }) {
  const [busy, setBusy] = useState(false);
  const [percent, setPercent] = useState(0);
  const [fault, setFault] = useState("");
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const file = new FormData(event.currentTarget).get("cover");
    if (!(file instanceof File) || !file.size) return;
    setBusy(true);
    setFault("");
    setPercent(0);
    try {
      await upload("/media/" + mediaId + "/cover", "PUT", file, setPercent);
      saved();
    } catch (error) { setFault(message(error)); }
    finally { setBusy(false); }
  }
  return <Dialog title="Eigenes Cover hochladen" close={close} busy={busy}>
    <form className="dialog-form" onSubmit={submit}>
      {fault && <Fault text={fault} />}
      <label>Cover-Datei<input name="cover" type="file" accept="image/jpeg,image/png,image/webp" required /></label>
      <p className="field-note">JPG, PNG oder WebP bis 10 MB.</p>
      {busy && <progress aria-label="Upload-Fortschritt" value={percent} max={100} />}
      <button className="btn primary" type="submit" disabled={busy}>{busy ? "Wird hochgeladen …" : "Cover speichern"}</button>
    </form>
  </Dialog>;
}
