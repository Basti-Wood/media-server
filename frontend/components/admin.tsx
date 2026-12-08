"use client";

import { useState, type FormEvent } from "react";
import Link from "next/link";
import { Check, LibraryBig, LockKeyhole, RefreshCw, Shield, SlidersHorizontal, Trash2, UserRound, Users } from "lucide-react";
import { api, message, useRemote } from "../lib/api";
import { kinds, type Account, type AccountStatus, type AdminSettings, type Kind, type Role } from "../lib/types";
import { Dialog, Empty, Fault, Loading, mediaPath } from "./common";

const statuses: Record<AccountStatus, string> = { pending: "Wartet auf Freigabe", active: "Freigegeben", blocked: "Gesperrt" };
const configKeys = [
  ["youtube_enabled", "YouTube-Einbettungen"],
  ["vimeo_enabled", "Vimeo-Einbettungen"],
  ["streams_enabled", "Autorisierte MP4- und HLS-Streams"],
  ["links_enabled", "Externe Folgen- und Kapitellinks"],
  ["tmdb_enabled", "TMDB für Titel und Cover"],
  ["mangadex_enabled", "MangaDex für Suche und Kapitelupdates"],
  ["doodstream_enabled", "DoodStream für automatische Serienimporte"],
  ["tvmaze_enabled", "TVmaze für Folgen und Sendetermine"],
] as const;

type ManagedTitle = { id: string; title: string; kind: Kind; shared: boolean };
const titlesPerPage = 40;

function AdminTitles() {
  const [query, setQuery] = useState("");
  const [kind, setKind] = useState("");
  const [offset, setOffset] = useState(0);
  const [revision, setRevision] = useState(0);
  const [target, setTarget] = useState<ManagedTitle | null>(null);
  const [busy, setBusy] = useState(false);
  const [fault, setFault] = useState("");
  const [notice, setNotice] = useState("");
  const parameters = new URLSearchParams({ q: query.trim(), offset: String(offset), limit: String(titlesPerPage) });
  if (kind) parameters.set("kind", kind);
  const titles = useRemote<{ items: ManagedTitle[]; next: number | null }>("/admin/media?" + parameters, revision);

  async function deleteTitle() {
    if (!target) return;
    setBusy(true);
    setFault("");
    try {
      await api("/admin/media/" + target.id, "DELETE");
      setNotice(`„${target.title}“ wurde gelöscht.`);
      setTarget(null);
      if (titles.value?.items.length === 1 && offset) setOffset(Math.max(0, offset - titlesPerPage));
      setRevision((value) => value + 1);
    } catch (error) {
      setFault(message(error));
    } finally { setBusy(false); }
  }

  return <>
    <div className="filter-bar">
      <label>Titel suchen<input type="search" value={query} maxLength={240} onChange={(event) => {
        setQuery(event.target.value); setOffset(0); setNotice("");
      }} /></label>
      <label>Medienart<select value={kind} onChange={(event) => {
        setKind(event.target.value); setOffset(0); setNotice("");
      }}>
        <option value="">Alle Medien</option>
        {Object.entries(kinds).map(([key, name]) => <option key={key} value={key}>{name}</option>)}
      </select></label>
    </div>
    {notice && <div role="status" className="notice success"><Check size={18} />{notice}</div>}
    {titles.error ? <Fault text={titles.error} /> : !titles.value ? <Loading /> : <>
      {titles.value.items.length === 0 ? <Empty title="Keine Titel gefunden" /> :
        <section className="panel account-panel" aria-label="Titel verwalten">{titles.value.items.map((title) => <div className="account-row" key={title.id}>
          <div className="account-copy"><Link href={mediaPath(title)}><strong>{title.title}</strong></Link>
            <span>{kinds[title.kind]} · {title.shared ? "Freigegeben" : "Privat"}</span></div>
          <button type="button" className="btn danger" onClick={() => { setTarget(title); setFault(""); setNotice(""); }}>
            <Trash2 size={16} /> Titel löschen
          </button>
        </div>)}</section>}
      {(offset > 0 || titles.value.next !== null) && <div className="actions reader-pagination">
        <button type="button" className="btn" disabled={offset === 0} onClick={() => setOffset(Math.max(0, offset - titlesPerPage))}>Zurück</button>
        <button type="button" className="btn" disabled={titles.value.next === null} onClick={() => setOffset(offset + titlesPerPage)}>Weitere Titel</button>
      </div>}
    </>}
    {target && <Dialog title="Titel endgültig löschen" close={() => setTarget(null)} busy={busy}>
      <div className="dialog-form">
        {fault && <Fault text={fault} />}
        <p>„{target.title}“ mit allen Folgen, Uploads und Fortschritten aus BastiMedia löschen?</p>
        <button type="button" className="btn danger" disabled={busy} onClick={deleteTitle}>Endgültig löschen</button>
      </div>
    </Dialog>}
  </>;
}

export function AdminPanel({ account, onChange }: { account: Account; onChange: () => void }) {
  const [revision, setRevision] = useState(0);
  const [tab, setTab] = useState<"users" | "titles" | "settings">("users");
  const [busy, setBusy] = useState<string | null>(null);
  const [fault, setFault] = useState("");
  const [notice, setNotice] = useState("");
  const users = useRemote<Account[]>(tab === "users" ? "/admin/users" : null, revision);
  const settings = useRemote<AdminSettings>(tab === "settings" ? "/admin/settings" : null, revision);
  const items = (users.value ?? []).slice().sort((a, b) => Number(b.status === "pending") - Number(a.status === "pending"));
  const count = items.filter((user) => user.status === "pending").length;

  async function changeUser(user: Account, status: AccountStatus, role: Role) {
    setBusy(user.id);
    setFault("");
    setNotice("");
    try {
      await api("/admin/users/" + user.id, "PATCH", { status, role });
      setNotice(status === "blocked" ? user.name + " wurde gesperrt." : user.name + " wurde aktualisiert.");
      setRevision((value) => value + 1);
      if (user.id === account.id) onChange();
    } catch (error) {
      setFault(message(error));
    } finally {
      setBusy(null);
    }
  }

  async function saveSettings(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    setBusy("settings");
    setFault("");
    setNotice("");
    const toggles = Object.fromEntries(configKeys.map(([name]) => [name, form.has(name)]));
    try {
      await api("/admin/settings", "PUT", {
        app_name: form.get("app_name"), update_minutes: Number(form.get("update_minutes")), ...toggles,
      });
      setNotice("Einstellungen gespeichert.");
      setRevision((value) => value + 1);
      onChange();
    } catch (error) {
      setFault(message(error));
    } finally {
      setBusy(null);
    }
  }

  async function refresh() {
    setBusy("refresh");
    setFault("");
    setNotice("");
    try {
      await api("/admin/refresh", "POST");
      setNotice("Quellenprüfung angefordert. Lade den Status nach dem nächsten Durchlauf neu.");
      setRevision((value) => value + 1);
    } catch (error) {
      setFault(message(error));
    } finally {
      setBusy(null);
    }
  }

  return <>
    <header className="page-heading"><div><h1>Administration</h1><p>Accounts freigeben, Rollen vergeben und Medienquellen verwalten.</p></div></header>
    <div className="tabs" aria-label="Admin-Bereiche">
      <button className={tab === "users" ? "selected" : ""} onClick={() => { setTab("users"); setNotice(""); setFault(""); }}><Users size={17} /> Accounts{count > 0 ? " · " + count : ""}</button>
      <button className={tab === "titles" ? "selected" : ""} onClick={() => { setTab("titles"); setNotice(""); setFault(""); }}><LibraryBig size={17} /> Titel</button>
      <button className={tab === "settings" ? "selected" : ""} onClick={() => { setTab("settings"); setNotice(""); setFault(""); }}><SlidersHorizontal size={17} /> Einstellungen</button>
    </div>
    {fault && <Fault text={fault} />}
    {notice && <div role="status" className="notice success"><Check size={18} />{notice}</div>}
    {tab === "users" && (users.error ? <Fault text={users.error} /> : !users.value ? <Loading /> :
      items.length === 0 ? <Empty title="Keine Accounts vorhanden" /> :
      <section className="panel account-panel" aria-label="Accounts">{items.map((user) => <div className="account-row" key={user.id}>
        <div className="account-icon">{user.role === "admin" ? <Shield size={20} /> : <UserRound size={20} />}</div>
        <div className="account-copy"><strong>{user.name}{user.id === account.id ? " (du)" : ""}</strong>
          {user.email && <span>{user.email}</span>}
          <span>{statuses[user.status]} · {user.role === "admin" ? "Admin" : "Mitglied"}</span>
        </div>
        <div className="actions">
          {user.status !== "active" && <>
            <button className="btn primary" disabled={busy !== null} onClick={() => changeUser(user, "active", "member")}>Freigeben</button>
            <button className="btn" disabled={busy !== null} onClick={() => changeUser(user, "active", "admin")}>Als Admin freigeben</button>
          </>}
          {user.status === "active" && <button className="btn" disabled={busy !== null} onClick={() => changeUser(user, "active", user.role === "admin" ? "member" : "admin")}>
            {user.role === "admin" ? "Adminrechte entziehen" : "Zum Admin machen"}
          </button>}
          {user.status !== "blocked" && <button className="btn danger" disabled={busy !== null} onClick={() => changeUser(user, "blocked", "member")}><LockKeyhole size={15} /> Sperren</button>}
        </div>
      </div>)}</section>)}
    {tab === "titles" && <AdminTitles />}
    {tab === "settings" && (settings.error ? <Fault text={settings.error} /> : !settings.value ? <Loading /> : <>
      <form key={revision} className="panel settings-form" onSubmit={saveSettings}>
        <div className="form-grid">
          <label>App-Name<input name="app_name" defaultValue={settings.value.app_name} maxLength={70} required /></label>
          <label>Update-Intervall in Minuten<input type="number" name="update_minutes" defaultValue={settings.value.update_minutes} min={10} max={1440} required /></label>
        </div>
        <h2>Medienquellen</h2>
        <div className="toggle-list">{configKeys.map(([key, title]) => <label className="toggle" key={key}>
          <input type="checkbox" name={key} defaultChecked={settings.value![key]} /><span>{title}</span>
        </label>)}</div>
        <button type="submit" className="btn primary" disabled={busy !== null}>Einstellungen speichern</button>
      </form>
      <section className="panel settings-form">
        <h2>Serverstatus</h2>
        <dl className="data-list">
          <dt>Adresse</dt><dd>{settings.value.origin}</dd>
          <dt>Google-Anmeldung</dt><dd>{settings.value.google_configured ? "Eingerichtet" : "Serverkonfiguration ausstehend"}</dd>
          <dt>Google-Weiterleitungs-URI</dt><dd><code>{settings.value.google_redirect_uri}</code></dd>
          <dt>TMDB</dt><dd>{settings.value.tmdb_configured ? "Eingerichtet" : "API-Token ausstehend"}</dd>
          <dt>Video-Ursprünge</dt><dd>{settings.value.video_origins.join(", ") || "Serverkonfiguration ausstehend"}</dd>
          <dt>Upload-Grenzen</dt><dd>Video {settings.value.video_upload_mb} MB · EPUB {settings.value.epub_upload_mb} MB</dd>
          <dt>URL-Vorlagen und eingebettete Seiten</dt><dd>{settings.value.release_url_origins.join(", ") || "RELEASE_URL_ORIGINS in der .env eintragen"}</dd>
          <dt>DoodStream</dt><dd>{settings.value.doodstream_configured ? "Eingerichtet" : "API-Key und Player-Ursprung ausstehend"}</dd>
          <dt>Quellenprüfung</dt><dd>{settings.value.refresh_pending ? "Wartet auf den Worker" : settings.value.refresh_message ?? "Ausstehend"}</dd>
        </dl>
        <div className="actions"><button type="button" className="btn" disabled={busy !== null} onClick={refresh}><RefreshCw size={17} /> Quellen prüfen</button>
          <button type="button" className="btn quiet" onClick={() => setRevision((value) => value + 1)}>Status neu laden</button></div>
      </section>
    </>)}
  </>;
}
