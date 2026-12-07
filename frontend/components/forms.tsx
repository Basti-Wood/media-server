"use client";

import { useState, type FormEvent } from "react";
import { ArrowUpToLine } from "lucide-react";
import { api, message, upload } from "../lib/api";
import { kinds, languages, videoKind, type Candidate, type Kind, type Media, type SourceKind } from "../lib/types";
import { Dialog, Fault } from "./common";

type OnSaved = (id: string) => void;

export function MediaForm({ current, candidate, isAdmin, close, saved }: {
  current?: Media; candidate?: Candidate; isAdmin: boolean; close: () => void; saved: OnSaved;
}) {
  const values = current ?? candidate;
  const [busy, setBusy] = useState(false);
  const [fault, setFault] = useState("");

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    setBusy(true);
    setFault("");
    try {
      const result = await api<{ id: string }>(current ? "/media/" + current.id : "/media", current ? "PUT" : "POST", {
        title: form.get("title"), kind: current?.kind ?? candidate?.kind ?? form.get("kind"),
        author: form.get("author"), description: form.get("description"),
        shared: isAdmin ? form.has("shared") : current?.shared ?? false,
        language: form.get("language"),
        cover: values?.cover?.startsWith("https://") ? values.cover : null,
        provider: candidate?.provider, external_id: candidate?.external_id,
      });
      saved(result.id);
    } catch (error) {
      setFault(message(error));
    } finally {
      setBusy(false);
    }
  }

  return <Dialog title={current ? "Titel bearbeiten" : "Titel hinzufügen"} close={close} busy={busy}>
    <form className="dialog-form" onSubmit={submit}>
      {fault && <Fault text={fault} />}
      <label>Titel<input name="title" defaultValue={values?.title} maxLength={240} required autoFocus /></label>
      <div className="form-grid">
        {!values && <label>Medienart<select name="kind" defaultValue="series">
          {Object.entries(kinds).filter(([id]) => id !== "epub").map(([id, title]) => <option value={id} key={id}>{title}</option>)}
        </select></label>}
        <label>Bevorzugte Sprache<select name="language" defaultValue={current?.language ?? "en"}>
          {languages.map(([id, title]) => <option value={id} key={id}>{title}</option>)}
        </select></label>
        <label>Autor oder Studio<input name="author" defaultValue={values?.author} maxLength={240} /></label>
      </div>
      <label>Beschreibung<textarea name="description" rows={4} defaultValue={values?.description} maxLength={6000} /></label>
      {isAdmin && <label className="toggle"><input name="shared" type="checkbox" defaultChecked={current?.shared} />Für freigegebene Accounts sichtbar</label>}
      <button className="btn primary" type="submit" disabled={busy}>{busy ? "Wird gespeichert …" : "Titel speichern"}</button>
    </form>
  </Dialog>;
}

export function BookUpload({ close, saved }: { close: () => void; saved: OnSaved }) {
  const [busy, setBusy] = useState(false);
  const [percent, setPercent] = useState(0);
  const [fault, setFault] = useState("");
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const file = new FormData(event.currentTarget).get("epub");
    if (!(file instanceof File) || !file.size) return;
    setBusy(true);
    setFault("");
    setPercent(0);
    try {
      const result = await upload<{ id: string }>("/uploads/epub", "POST", file, setPercent);
      saved(result.id);
    } catch (error) {
      setFault(message(error));
    } finally {
      setBusy(false);
    }
  }
  return <Dialog title="EPUB hochladen" close={close} busy={busy}>
    <form className="dialog-form" onSubmit={submit}>
      <label>EPUB-Datei<input type="file" name="epub" accept=".epub,application/epub+zip" required /></label>
      {fault && <Fault text={fault} />}
      {busy && <progress aria-label="Upload-Fortschritt" value={percent} max={100} />}
      <button className="btn primary" type="submit" disabled={busy}><ArrowUpToLine size={17} />{busy ? "Wird hochgeladen …" : "Buch hochladen"}</button>
    </form>
  </Dialog>;
}

export function ReleaseForm({ media, close, saved }: { media: Media; close: () => void; saved: OnSaved }) {
  const [busy, setBusy] = useState(false);
  const [fault, setFault] = useState("");
  const video = videoKind(media.kind);
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const date = String(form.get("announced") ?? "");
    setBusy(true);
    setFault("");
    try {
      const result = await api<{ id: string }>("/media/" + media.id + "/releases", "POST", {
        number: form.get("number"), title: form.get("title"), season: Number(form.get("season") ?? 1),
        announced_at: date ? Math.floor(new Date(date).getTime() / 1000) : null,
      });
      saved(result.id);
    } catch (error) {
      setFault(message(error));
    } finally {
      setBusy(false);
    }
  }
  return <Dialog title={video ? "Folge hinzufügen" : "Kapitel hinzufügen"} close={close} busy={busy}>
    <form className="dialog-form" onSubmit={submit}>
      {fault && <Fault text={fault} />}
      <div className="form-grid">
        {video && media.kind !== "film" && <label>Staffel<input type="number" name="season" min={0} max={999} defaultValue={1} required /></label>}
        <label>{video ? "Folgennummer" : "Kapitelnummer"}<input name="number" defaultValue={media.kind === "film" ? "1" : undefined} maxLength={90} required autoFocus /></label>
      </div>
      <label>Titel<input name="title" maxLength={220} placeholder="Optional" /></label>
      <label>Angekündigt für<input name="announced" type="datetime-local" /></label>
      <button className="btn primary" type="submit" disabled={busy}>Weiter zur Quelle</button>
    </form>
  </Dialog>;
}

export function SourceForm({ kind, release, close, saved }: {
  kind: Kind; release: string; close: () => void; saved: () => void;
}) {
  const video = videoKind(kind);
  const [type, setType] = useState<SourceKind>(video ? "upload" : "link");
  const [busy, setBusy] = useState(false);
  const [percent, setPercent] = useState(0);
  const [fault, setFault] = useState("");

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const path = "/releases/" + release;
    setBusy(true);
    setPercent(0);
    setFault("");
    try {
      if (type === "upload") {
        const file = form.get("file");
        if (!(file instanceof File) || !file.size) throw new Error("Wähle eine MP4-Datei.");
        await upload(path + "/file", "PUT", file, setPercent);
      } else {
        await api(path + "/sources", "POST", {
          kind: type, url: form.get("url"), label: form.get("label"), language: form.get("language"),
        });
      }
      saved();
    } catch (error) {
      setFault(message(error));
    } finally {
      setBusy(false);
    }
  }

  return <Dialog title="Quelle hinzufügen" close={close} busy={busy}>
    <form className="dialog-form" onSubmit={submit}>
      {fault && <Fault text={fault} />}
      <label>Art der Quelle<select value={type} onChange={(event) => setType(event.target.value as SourceKind)} disabled={busy}>
        {video && <>
          <option value="upload">Eigener MP4-Upload</option>
          <option value="embed">Offizieller YouTube- oder Vimeo-Player</option>
          <option value="stream">Autorisierter MP4- oder HLS-Stream</option>
        </>}
        <option value="link">Externer Folgen- oder Kapitellink</option>
      </select></label>
      {type === "upload" ? <label>Video-Datei<input name="file" type="file" accept=".mp4,video/mp4" required /></label> :
        <>
          <label>HTTPS-Adresse<input name="url" type="url" maxLength={2500} placeholder="https://" required /></label>
          {type === "stream" && <p className="field-note">Der Stream muss auf einem freigegebenen Video-Ursprung liegen.</p>}
          <div className="form-grid">
            <label>Anzeigename<input name="label" placeholder="Optional" maxLength={100} /></label>
            <label>Sprache<select name="language" defaultValue="">
              <option value="">Nicht angegeben</option>
              {languages.map(([id, title]) => <option value={id} key={id}>{title}</option>)}
            </select></label>
          </div>
        </>}
      {busy && type === "upload" && <progress aria-label="Upload-Fortschritt" value={percent} max={100} />}
      <button className="btn primary" type="submit" disabled={busy}>{busy ? "Wird gespeichert …" : "Quelle speichern"}</button>
    </form>
  </Dialog>;
}
