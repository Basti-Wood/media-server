"use client";

import { FolderOpen } from "lucide-react";
import { useId, useState, type FormEvent } from "react";
import { api, message, useRemote } from "../lib/api";
import type { Media } from "../lib/types";
import { Dialog, Fault, Loading } from "./common";

type Folder = { id: string; name: string };

export type DoodStreamBinding = {
  folder_id: string;
  folder_name: string;
  default_season: number;
  last_synced_at: number | null;
  sync_error: string | null;
};

export function DoodStreamImport({ media, binding, close, saved }: {
  media?: Media;
  binding?: DoodStreamBinding | null;
  close: () => void;
  saved: (id: string) => void;
}) {
  const folderLabel = useId();
  const [trail, setTrail] = useState<Folder[]>([]);
  const [selection, setSelection] = useState("");
  const [busy, setBusy] = useState(false);
  const [fault, setFault] = useState("");
  const [kind, setKind] = useState(media?.kind ?? "series");
  const current = trail.at(-1);
  const result = useRemote<Folder[]>("/admin/doodstream/folders?parent=" + (current?.id ?? "0"));
  const chosen = result.value?.find((folder) => folder.id === selection);
  const target = chosen ?? current ?? (binding ? { id: binding.folder_id, name: binding.folder_name } : undefined);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!target) return;
    const values = new FormData(event.currentTarget);
    setBusy(true);
    setFault("");
    try {
      const title = String(values.get("title") ?? "").trim();
      const savedMedia = await api<{ id: string }>("/admin/doodstream/import", "POST", {
        folder_id: target.id,
        folder_name: target.name,
        media_id: media?.id,
        kind,
        ...(title ? { title } : {}),
        default_season: kind === "film" ? 1 : Number(values.get("default_season")),
      });
      saved(savedMedia.id);
    } catch (error) {
      setFault(message(error));
    } finally { setBusy(false); }
  }

  return <Dialog title={media ? "DoodStream-Ordner verbinden" : "Aus DoodStream importieren"} close={close} busy={busy}>
    <form className="dialog-form" onSubmit={submit}>
      {fault && <Fault text={fault} />}
      {result.error && <Fault text={result.error} />}
      {!result.error && !result.value && <Loading label="DoodStream-Ordner werden geladen" />}
      <label>
        <span id={folderLabel}>Ordner{current ? " in " + current.name : ""}</span>
        <select aria-labelledby={folderLabel} value={selection} disabled={busy || !result.value} onChange={(event) => setSelection(event.target.value)}>
          <option value="">{current ? "Diesen Ordner wählen" : binding ? "Verknüpft · " + binding.folder_name : "Ordner auswählen"}</option>
          {result.value?.map((folder) => <option key={folder.id} value={folder.id}>{folder.name}</option>)}
        </select>
      </label>
      <div className="actions">
        {current && <button className="btn quiet" type="button" disabled={busy} onClick={() => {
          setTrail(trail.slice(0, -1));
          setSelection("");
        }}>Übergeordneter Ordner</button>}
        {chosen && <button className="btn quiet" type="button" disabled={busy} onClick={() => {
          setTrail([...trail, chosen]);
          setSelection("");
        }}><FolderOpen size={16} /> Unterordner anzeigen</button>}
      </div>
      {!media && <div className="form-grid">
        <label>Titel<input name="title" maxLength={240} placeholder={target?.name ?? "Ordnername übernehmen"} /></label>
        <label>Medienart<select value={kind} onChange={(event) => setKind(event.target.value as typeof kind)}>
          <option value="series">Serie</option><option value="anime">Anime</option><option value="film">Film</option>
        </select></label>
      </div>}
      {kind !== "film" && <>
        <label>Staffel für Dateien ohne Staffelnummer
          <input type="number" name="default_season" min={0} max={999} defaultValue={binding?.default_season ?? 1} required />
        </label>
        <p className="field-note">Dateinamen wie S02E03 oder Folge 3 ordnen Videos automatisch einer Episode zu.</p>
      </>}
      <button className="btn primary" type="submit" disabled={!target || busy}>
        {busy ? "Wird gespeichert …" : media ? "Ordner verbinden" : "Import starten"}
      </button>
    </form>
  </Dialog>;
}
