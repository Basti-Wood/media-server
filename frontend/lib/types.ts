export type Kind = "anime" | "series" | "film" | "manga" | "manhwa" | "manhua" | "epub";
export type LibraryStatus = "watching" | "reading" | "planned" | "completed" | "on_hold" | "dropped";
export type AccountStatus = "pending" | "active" | "blocked";
export type Role = "member" | "admin";
export type SourceKind = "upload" | "stream" | "embed" | "link";

export interface Account {
  id: string;
  name: string;
  email: string | null;
  role: Role;
  status: AccountStatus;
  created_at: number;
}

export interface Session {
  user: Account | null;
  google_enabled: boolean;
  doodstream_available: boolean;
  app_name: string;
}

export interface Source {
  id: string;
  kind: SourceKind;
  provider: string;
  label: string;
  language: string;
  url: string;
  mime: string | null;
  original_name: string | null;
  enabled: boolean;
  inline_page: boolean;
  native_stream: boolean;
  chapter_reader: boolean;
}

export interface Progress {
  revision: number;
  source_id: string | null;
  seconds: number | null;
  duration: number | null;
  cfi: string | null;
  page: number | null;
  finished: boolean;
  updated_at: number | null;
}

export interface Release {
  id: string;
  number: string;
  season: number;
  title: string;
  announced_at: number | null;
  available_at: number | null;
  sources: Source[];
  progress: Progress;
}

export interface Media {
  id: string;
  kind: Kind;
  title: string;
  author: string;
  description: string;
  cover: string | null;
  shared: boolean;
  editable: boolean;
  language: string;
  provider: string | null;
  external_id: string | null;
  owned: boolean;
  new_count: number;
  release_count: number;
  status: LibraryStatus | null;
  favorite: boolean;
  notes: string;
  next_release: string | null;
  resume: Release | null;
}

export interface TitleFeed {
  name: "MangaDex" | "TVmaze";
  url: string;
  checked_at: number | null;
  error: string | null;
}

export interface ReleaseTemplate {
  pattern: string;
  daily_time: string;
  timezone: string;
  start_season: number;
  start_number: number;
  next_season: number;
  next_number: number;
  active: boolean;
  initial_complete: boolean;
  next_check_at: number;
  last_checked_at: number | null;
  error: string | null;
}

export type Details = Media & { releases: Release[]; title_feeds: TitleFeed[] };

export interface Home {
  resume: Media[];
  new: Media[];
  recent: Media[];
  favorites: Media[];
}

export interface Library {
  items: Media[];
  next: number | null;
}

export interface Candidate {
  kind: Kind;
  title: string;
  description: string;
  author: string;
  cover: string | null;
  provider: "tmdb" | "mangadex";
  external_id: string;
  year: string | number | null;
}

export interface Search {
  local: Media[];
  external: Candidate[];
  warnings: string[];
}

export interface AdminSettings {
  app_name: string;
  update_minutes: number;
  youtube_enabled: boolean;
  vimeo_enabled: boolean;
  streams_enabled: boolean;
  links_enabled: boolean;
  tmdb_enabled: boolean;
  mangadex_enabled: boolean;
  doodstream_enabled: boolean;
  tvmaze_enabled: boolean;
  last_refresh: number | null;
  refresh_message: string | null;
  refresh_pending: boolean;
  video_origins: string[];
  release_url_origins: string[];
  google_configured: boolean;
  google_redirect_uri: string;
  tmdb_configured: boolean;
  doodstream_configured: boolean;
  video_upload_mb: number;
  epub_upload_mb: number;
  origin: string;
}

export const kinds: Record<Kind, string> = {
  anime: "Anime",
  series: "Serien",
  film: "Filme",
  manga: "Manga",
  manhwa: "Manhwa",
  manhua: "Manhua",
  epub: "Bücher",
};

export const statuses: Record<LibraryStatus, string> = {
  planned: "Geplant",
  watching: "Am Schauen",
  reading: "Am Lesen",
  completed: "Abgeschlossen",
  on_hold: "Pausiert",
  dropped: "Abgebrochen",
};

export const languages: [string, string][] = [["en", "Englisch"], ["de", "Deutsch"], ["ja", "Japanisch"], ["ko", "Koreanisch"], ["zh", "Chinesisch"], ["fr", "Französisch"], ["es", "Spanisch"]];

export function videoKind(kind: Kind) {
  return kind === "anime" || kind === "series" || kind === "film";
}

export function releaseLabel(kind: Kind, release: Pick<Release, "season" | "number" | "title">) {
  if (kind === "epub") return "EPUB";
  if (kind === "film") return release.title || "Film";
  if (videoKind(kind)) return "S" + release.season + (release.number === "Special" ? " · Special" : " · Folge " + release.number);
  return "Kapitel " + release.number;
}
