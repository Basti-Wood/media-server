"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";
import Link from "next/link";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { ArrowRight, BookOpen, Clock3, Compass, FolderDown, Home as HomeIcon, LibraryBig, Link2, LockKeyhole, LogOut, Play, Plus, Search as SearchIcon, Shield, Upload } from "lucide-react";
import { api, message, useRemote } from "../lib/api";
import { kinds, releaseLabel, statuses, type Candidate, type Home, type Kind, type Library, type LibraryStatus, type Search, type Session } from "../lib/types";
import { AdminPanel } from "./admin";
import { Brand, Card, Empty, Fault, Loading, mediaPath, Poster, Section } from "./common";
import { MediaDetail } from "./detail";
import { DoodStreamImport } from "./doodstream";
import { TitleLinkForm } from "./automatic-source";
import { BookUpload, MediaForm } from "./forms";

function Login({ state, onLogin, googleError }: { state: Session; onLogin: () => void; googleError: boolean }) {
  const [busy, setBusy] = useState(false);
  const [fault, setFault] = useState("");
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    setBusy(true);
    setFault("");
    try {
      await api("/auth/login", "POST", { username: form.get("username"), password: form.get("password") });
      onLogin();
    } catch (error) { setFault(message(error)); }
    finally { setBusy(false); }
  }
  const form = <form className="login-form" onSubmit={submit}>
    <label>Benutzername<input name="username" autoComplete="username" required /></label>
    <label>Passwort<input type="password" name="password" autoComplete="current-password" required /></label>
    <button className="btn primary" type="submit" disabled={busy}>{busy ? "Anmeldung läuft …" : "Anmelden"}</button>
  </form>;
  return <main className="auth-page">
    <div className="auth-card">
      <Brand name={state.app_name} />
      <h1>Anmelden</h1>
      <p>Deine Mediathek für Serien, Anime und Bücher.</p>
      {googleError && <Fault text="Google konnte die Anmeldung nicht bestätigen. Bitte starte sie erneut." />}
      {fault && <Fault text={fault} />}
      {state.google_enabled ? <>
        <a className="btn primary google-button" href="/api/v1/auth/google/start">Mit Google anmelden <ArrowRight size={17} /></a>
        <p className="field-note">Neue Accounts werden zuerst von einem Admin freigegeben.</p>
        <details className="local-login"><summary>Lokale Admin-Anmeldung</summary>{form}</details>
      </> : form}
    </div>
  </main>;
}

function AwaitApproval({ state, refresh, logout }: { state: Session; refresh: () => void; logout: () => void }) {
  useEffect(() => {
    const timer = window.setInterval(refresh, 8000);
    return () => window.clearInterval(timer);
  }, [refresh]);
  const blocked = state.user?.status === "blocked";
  return <main className="auth-page"><div className="auth-card">
    <Brand name={state.app_name} />
    <div className="approval-icon">{blocked ? <LockKeyhole size={27} /> : <Clock3 size={27} />}</div>
    <h1>{blocked ? "Zugang gesperrt" : "Freigabe ausstehend"}</h1>
    <p>{blocked ? "Ein Admin kann deinen Zugang wieder freigeben." : "Ein Admin muss deinen Account freigeben. Sobald dein Zugang bereit ist, öffnet sich die Mediathek."}</p>
    {state.user?.email && <p className="signed-in">{state.user.email}</p>}
    <div className="actions"><button className="btn primary" onClick={refresh}>Status prüfen</button><button className="btn quiet" onClick={logout}>Abmelden</button></div>
  </div></main>;
}

function Dashboard({ revision, add, book, link, doodstream }: {
  revision: number; add: () => void; book: () => void; link: () => void; doodstream?: () => void;
}) {
  const result = useRemote<Home>("/home", revision);
  if (result.error) return <Fault text={result.error} />;
  if (!result.value) return <Loading />;
  const { resume, recent, new: updates, favorites } = result.value;
  const featured = resume[0] ?? updates[0] ?? recent.find((item) => item.next_release);
  return <>
    <header className="page-heading split"><div><h1>Deine Mediathek</h1><p>Serien, Anime und Bücher, bereit zum Weitermachen.</p></div>
      <div className="actions">{doodstream && <button className="btn" onClick={doodstream}><FolderDown size={17} /> DoodStream importieren</button>}
        <button className="btn" onClick={link}><Link2 size={17} /> Per Titellink hinzufügen</button>
        <button className="btn" onClick={book}><Upload size={17} /> EPUB hochladen</button>
        <button className="btn primary" onClick={add}><Plus size={18} /> Titel hinzufügen</button></div>
    </header>
    {featured && <section className="feature" aria-label="Schnellzugriff">
      <div className="feature-copy">
        <span className="tag">{kinds[featured.kind]}</span><h2>{featured.title}</h2>
        {featured.resume && <p>{releaseLabel(featured.kind, featured.resume)}</p>}
        {featured.description && <p className="description">{featured.description}</p>}
        <Link className="btn primary" href={mediaPath(featured, featured.next_release)}><Play size={16} fill="currentColor" />
          {featured.resume ? "Weitermachen" : "Titel öffnen"}</Link>
      </div>
      <Poster item={featured} lazy={false} />
    </section>}
    {!recent.length && <Empty title="Deine Bibliothek ist leer" text="Füge eine Serie hinzu oder lade ein EPUB hoch, um loszulegen."
      action={<Link className="btn" href="/katalog"><Compass size={17} /> Zum Katalog</Link>} />}
    <Section title="Weitermachen" items={resume} resume>
      <p className="muted section-empty">Hier erscheinen Folgen und Bücher, die du angefangen hast.</p>
    </Section>
    <Section title="Neue Inhalte" items={updates}>
      <p className="muted section-empty">Aktuell gibt es keine neuen Folgen oder Kapitel in deiner Bibliothek.</p>
    </Section>
    {recent.length > 0 && <Section title="Zuletzt hinzugefügt" items={recent} />}
    {favorites.length > 0 && <Section title="Favoriten" items={favorites} />}
  </>;
}

function LibraryView({ scope, revision, add, initialKind }: { scope: "library" | "catalog"; revision: number; add: () => void; initialKind: Kind | "" }) {
  const [kind, setKind] = useState<Kind | "">(initialKind);
  const [status, setStatus] = useState<LibraryStatus | "">("");
  const [owned, setOwned] = useState(false);
  const [page, setPage] = useState(0);
  const path = "/library?" + new URLSearchParams({
    scope, offset: String(page), ...(owned ? { owned: "true" } : {}), ...(kind ? { kind } : {}), ...(status ? { status } : {}),
  }).toString();
  const data = useRemote<Library>(path, revision);
  const items = data.value?.items ?? [];
  return <>
    <header className="page-heading split"><div><h1>{scope === "catalog" ? "Katalog" : "Bibliothek"}</h1>
      <p>{scope === "catalog" ? "Deine Titel und die für dich freigegebenen Medien." : "Verfolgte Titel, Favoriten und dein Fortschritt."}</p></div>
      <button className="btn primary" onClick={add}><Plus size={18} /> Titel hinzufügen</button>
    </header>
    <div className="filter-bar">
      <label>Medienart<select value={kind} onChange={(event) => { setKind(event.target.value as Kind | ""); setPage(0); }}>
        <option value="">Alle Medien</option>{Object.entries(kinds).map(([key, title]) => <option value={key} key={key}>{title}</option>)}
      </select></label>
      {scope === "library" && <label>Status<select value={status} onChange={(event) => { setStatus(event.target.value as LibraryStatus | ""); setPage(0); }}>
        <option value="">Alle Status</option>{Object.entries(statuses).map(([key, title]) => <option value={key} key={key}>{title}</option>)}
      </select></label>}
      <label className="toggle"><input type="checkbox" checked={owned} onChange={(event) => { setOwned(event.target.checked); setPage(0); }} /> Eigene Uploads</label>
    </div>
    {data.error ? <Fault text={data.error} /> : !data.value ? <Loading /> :
      items.length ? <div className="shelf">{items.map((item) => <Card item={item} key={item.id} />)}</div> :
        <Empty title="Keine Titel gefunden" text="Passe die Filter an oder füge einen Titel hinzu." />}
    {(page > 0 || data.value?.next) && <div className="actions pagination">
      <button className="btn" disabled={page === 0} onClick={() => setPage(Math.max(0, page - 40))}>Zurück</button>
      <button className="btn" disabled={!data.value?.next} onClick={() => setPage(data.value?.next ?? 0)}>Weiter</button>
    </div>}
  </>;
}

function SearchView({ query, pick }: { query: string; pick: (candidate: Candidate) => void }) {
  const [kind, setKind] = useState<Kind | "">("");
  const result = useRemote<Search>(query.trim().length >= 2 ? "/search?" + new URLSearchParams({ q: query, ...(kind ? { kind } : {}) }) : null);
  return <>
    <header className="page-heading"><div><h1>Suche</h1>{query && <p>Ergebnisse für „{query}“</p>}</div></header>
    <div className="filter-bar"><label>Medienart<select value={kind} onChange={(event) => setKind(event.target.value as Kind | "")}>
      <option value="">Alle Medien</option>{Object.entries(kinds).map(([key, name]) => <option key={key} value={key}>{name}</option>)}
    </select></label></div>
    {query.trim().length < 2 ? <Empty title="Titel suchen" text="Gib mindestens zwei Zeichen in die Suche ein." /> : result.error ? <Fault text={result.error} /> :
      !result.value ? <Loading /> : <>
        {result.value.warnings.map((warning) => <p className="notice" key={warning}>{warning}</p>)}
        {result.value.local.length > 0 && <Section title="In deiner Mediathek" items={result.value.local} />}
        {result.value.external.length > 0 && <section className="content-section">
          <div className="section-title"><h2>Weitere Titel</h2></div>
          <div className="shelf">{result.value.external.map((item) => <button className="media-card candidate" key={item.provider + item.external_id} onClick={() => pick(item)}>
            <div className="card-cover"><Poster item={item} /><span className="card-play"><Plus size={21} /></span></div>
            <div className="card-meta"><strong>{item.title}</strong><span>{kinds[item.kind]} · {item.provider === "tmdb" ? "TMDB" : "MangaDex"}</span></div>
          </button>)}</div>
        </section>}
        {!result.value.local.length && !result.value.external.length && <Empty title="Keine Treffer" />}
      </>}
  </>;
}

export function BastiMedia() {
  const router = useRouter();
  const path = usePathname();
  const params = useSearchParams();
  const [sessionRevision, updateSession] = useState(0);
  const [contentRevision, updateContent] = useState(0);
  const [modal, setModal] = useState<"media" | "book" | "doodstream" | "title-link" | null>(null);
  const [candidate, setCandidate] = useState<Candidate>();
  const [fault, setFault] = useState("");
  const [search, setSearch] = useState(params.get("q") || "");
  const session = useRemote<Session>("/session", sessionRevision);
  const account = session.value?.user;
  const reloadSession = useCallback(() => updateSession((value) => value + 1), []);
  const refreshContent = () => updateContent((value) => value + 1);

  useEffect(() => {
    if ("serviceWorker" in navigator && window.isSecureContext && process.env.NODE_ENV === "production") {
      void navigator.serviceWorker.register("/sw.js").catch(() => undefined);
    }
  }, []);
  useEffect(() => { setSearch(params.get("q") || ""); }, [params]);

  async function logout() {
    try {
      await api("/auth/logout", "POST");
      setFault("");
      reloadSession();
      router.replace("/");
    } catch (error) { setFault(message(error)); }
  }
  function searchNow(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    router.push("/suche?q=" + encodeURIComponent(search.trim()));
  }
  function showMedia(chosen?: Candidate) {
    setCandidate(chosen);
    setModal("media");
  }
  function saved(id: string) {
    setModal(null);
    refreshContent();
    router.push(mediaPath({ id }));
  }

  if (session.error) return <main className="auth-page"><div className="auth-card"><Fault text={session.error} />
    <button className="btn" onClick={reloadSession}>Erneut versuchen</button></div></main>;
  if (!session.value) return <main className="auth-page"><Loading label="BastiMedia wird geladen" /></main>;
  if (!account) return <Login state={session.value} googleError={params.get("login") === "google"} onLogin={() => {
    router.replace("/");
    reloadSession();
  }} />;
  if (account.status !== "active") return <AwaitApproval state={session.value} refresh={reloadSession} logout={logout} />;

  const links = [
    { href: "/", name: "Home", icon: HomeIcon },
    { href: "/bibliothek", name: "Bibliothek", icon: LibraryBig },
    { href: "/katalog", name: "Katalog", icon: Compass },
    ...(account.role === "admin" ? [{ href: "/admin", name: "Admin", icon: Shield }] : []),
  ];
  const route = path.split("/").filter(Boolean);
  const category = params.get("art");
  const kind = category && category in kinds ? category as Kind : "";
  const nav = links.map(({ href, name, icon: Icon }) => <Link key={href} href={href} className={path === href ? "current" : ""}
      aria-current={path === href ? "page" : undefined}><Icon size={20} /><span>{name}</span></Link>);

  return <div className="site-shell">
    <aside className="sidebar">
      <Link href="/" aria-label={session.value.app_name + " Startseite"}><Brand name={session.value.app_name} /></Link>
      <nav className="desktop-nav" aria-label="Hauptnavigation">{nav}</nav>
      <div className="sidebar-catalog">{Object.entries(kinds).map(([value, name]) => <Link key={value} href={"/bibliothek?art=" + value}
        className={kind === value && path === "/bibliothek" ? "current" : ""}>{name}</Link>)}</div>
      <button type="button" className="sign-out" onClick={logout}><LogOut size={18} /> Abmelden</button>
    </aside>
    <div className="site-body">
      <header className="topbar">
        <Link href="/" className="mobile-brand"><Brand name={session.value.app_name} /></Link>
        <form className="searchbox" role="search" onSubmit={searchNow}>
          <label htmlFor="global-search" className="sr-only">Medien suchen</label>
          <button type="submit" aria-label="Suchen"><SearchIcon size={19} /></button>
          <input id="global-search" type="search" placeholder="Titel suchen" value={search} onChange={(event) => setSearch(event.target.value)} />
        </form>
        <div className="profile" title={account.name}><span className="avatar">{account.name.slice(0, 1).toUpperCase()}</span><span>{account.name}</span></div>
        <button className="icon-btn mobile-logout" onClick={logout} aria-label="Abmelden"><LogOut size={19} /></button>
      </header>
      <main className="workspace">
        {fault && <Fault text={fault} />}
        {!route.length && <Dashboard revision={contentRevision} add={() => showMedia()} book={() => setModal("book")}
          link={() => setModal("title-link")} doodstream={session.value.doodstream_available ? () => setModal("doodstream") : undefined} />}
        {route[0] === "bibliothek" && <LibraryView key={"library-" + kind} scope="library" initialKind={kind} revision={contentRevision} add={() => showMedia()} />}
        {route[0] === "katalog" && <LibraryView scope="catalog" initialKind="" revision={contentRevision} add={() => showMedia()} />}
        {route[0] === "suche" && <SearchView query={params.get("q") || ""} pick={showMedia} />}
        {route[0] === "admin" && (account.role === "admin" ? <AdminPanel account={account} onChange={reloadSession} /> : <Fault text="Für diesen Bereich brauchst du Admin-Rechte." />)}
        {route[0] === "titel" && route[1] && <MediaDetail key={route[1]} id={route[1]} releaseId={route[2]} account={account}
          doodstreamAvailable={session.value.doodstream_available} changed={refreshContent} />}
        {route.length > 0 && !["bibliothek", "katalog", "suche", "admin", "titel"].includes(route[0]) &&
          <Empty title="Diese Seite existiert nicht" action={<Link href="/" className="btn">Zur Startseite</Link>} />}
        <footer className="footer"><span>This product uses the TMDB API but is not endorsed or certified by TMDB.</span><a href="https://www.themoviedb.org/" rel="noreferrer" target="_blank">TMDB</a> · <a href="https://mangadex.org/" rel="noreferrer" target="_blank">MangaDex</a> · <a href="https://www.tvmaze.com/api#licensing" rel="noreferrer" target="_blank">TVmaze (CC BY-SA)</a></footer>
      </main>
    </div>
    <nav className="mobile-nav" aria-label="Mobile Navigation">{nav}
      <button aria-label="EPUB hochladen" onClick={() => setModal("book")}><BookOpen size={20} /><span>EPUB</span></button>
    </nav>
    {modal === "media" && <MediaForm candidate={candidate} isAdmin={account.role === "admin"} close={() => setModal(null)} saved={saved} />}
    {modal === "title-link" && <TitleLinkForm close={() => setModal(null)} saved={saved} />}
    {modal === "doodstream" && session.value.doodstream_available &&
      <DoodStreamImport close={() => setModal(null)} saved={saved} />}
    {modal === "book" && <BookUpload close={() => setModal(null)} saved={saved} />}
  </div>;
}
