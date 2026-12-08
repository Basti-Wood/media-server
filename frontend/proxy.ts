import { NextResponse, type NextRequest } from "next/server";

function httpsOrigins(configured = "") {
  return configured.split(",").map((value) => value.trim())
    .filter((value) => /^https:\/\/[a-z\d][a-z\d.-]+(?::443)?\/?$/i.test(value))
    .map((value) => new URL(value).origin).join(" ");
}

export function proxy(request: NextRequest) {
  const nonce = Buffer.from(crypto.randomUUID()).toString("base64");
  const dev = process.env.NODE_ENV === "development";
  const video = httpsOrigins(process.env.VIDEO_ORIGINS);
  const doodstream = httpsOrigins(process.env.DOODSTREAM_EMBED_ORIGIN);
  const pages = httpsOrigins(process.env.RELEASE_URL_ORIGINS);
  const frames = ["'self'", "blob:", "https://www.youtube-nocookie.com", "https://player.vimeo.com", doodstream, pages];
  const policy = [
    "default-src 'self'",
    "script-src 'self' 'nonce-" + nonce + "' 'strict-dynamic'" + (dev ? " 'unsafe-eval'" : ""),
    "style-src 'self' 'unsafe-inline'",
    "img-src 'self' data: blob: https://image.tmdb.org https://uploads.mangadex.org https://static.tvmaze.com",
    "font-src 'self' data:",
    "connect-src 'self' blob: data: " + video + (dev ? " ws:" : ""),
    "media-src 'self' blob: " + video,
    "frame-src " + frames.filter(Boolean).join(" "),
    "worker-src 'self' blob:",
    "object-src 'none'",
    "base-uri 'self'",
    "form-action 'self'",
    "frame-ancestors 'none'",
  ].join("; ");
  const headers = new Headers(request.headers);
  headers.set("x-nonce", nonce);
  headers.set("Content-Security-Policy", policy);
  const response = NextResponse.next({ request: { headers } });
  response.headers.set("Content-Security-Policy", policy);
  response.headers.set("Cache-Control", "private, no-store");
  response.headers.set("Referrer-Policy", "strict-origin-when-cross-origin");
  response.headers.set("X-Content-Type-Options", "nosniff");
  return response;
}

export const config = {
  matcher: ["/((?!api/|_next/|manifest.webmanifest|sw.js|offline.html|icon-|favicon.ico|apple-touch-icon.png).*)"],
};
