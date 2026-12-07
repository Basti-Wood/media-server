"use client";

import { useEffect, useState } from "react";

export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

function detail(data: unknown, fallback: string) {
  if (typeof data === "object" && data && "detail" in data && typeof data.detail === "string") {
    return data.detail;
  }
  return fallback;
}

export const message = (error: unknown) => error instanceof Error ? error.message : "Die Anfrage ist fehlgeschlagen.";

export async function api<T>(url: string, method = "GET", data?: unknown, signal?: AbortSignal, keepalive?: boolean): Promise<T> {
  const response = await fetch("/api/v1" + url, {
    method,
    headers: data === undefined ? { "X-BastiMedia-Client": "web" } :
      { "Content-Type": "application/json", "X-BastiMedia-Client": "web" },
    body: data === undefined ? undefined : JSON.stringify(data),
    cache: "no-store", signal, keepalive,
  });
  const result = response.status === 204 ? undefined : await response.json().catch(() => undefined);
  if (!response.ok) throw new ApiError(response.status, detail(result, "Die Anfrage ist fehlgeschlagen."));
  return result as T;
}

export function upload<T>(url: string, method: "POST" | "PUT", file: File, progress: (percent: number) => void): Promise<T> {
  return new Promise((resolve, reject) => {
    const request = new XMLHttpRequest();
    const separator = url.includes("?") ? "&" : "?";
    request.open(method, "/api/v1" + url + separator + "filename=" + encodeURIComponent(file.name));
    request.setRequestHeader("X-BastiMedia-Client", "web");
    request.setRequestHeader("Content-Type", "application/octet-stream");
    request.upload.onprogress = (event) => {
      if (event.lengthComputable) progress(Math.round(event.loaded * 100 / event.total));
    };
    request.onerror = () => reject(new Error("Die Verbindung zum Server wurde unterbrochen."));
    request.onload = () => {
      let result: unknown;
      try { result = JSON.parse(request.responseText); } catch { result = undefined; }
      if (request.status >= 200 && request.status < 300) resolve(result as T);
      else reject(new ApiError(request.status, detail(result, request.status === 413
        ? "Die Datei überschreitet das Upload-Limit des Servers oder Reverse Proxys."
        : "Der Upload ist fehlgeschlagen.")));
    };
    request.send(file);
  });
}

export function useRemote<T>(path: string | null, revision = 0): { value?: T; error?: string } {
  const [state, setState] = useState<{ path: string | null; value?: T; error?: string }>({ path: null });
  useEffect(() => {
    if (!path) return;
    const controller = new AbortController();
    api<T>(path, "GET", undefined, controller.signal).then(
      (value) => setState({ path, value }),
      (error) => { if (!controller.signal.aborted) setState({ path, error: message(error) }); },
    );
    return () => controller.abort();
  }, [path, revision]);
  return state.path === path ? state : {};
}
