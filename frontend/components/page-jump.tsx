"use client";

import { useState, type FormEvent } from "react";

export function PageJump({ page, total, onJump }: {
  page: number; total: number; onJump: (page: number) => void;
}) {
  const [draft, setDraft] = useState<string | null>(null);

  function jump(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const number = Number(draft ?? page);
    if (Number.isInteger(number) && number >= 1 && number <= total) {
      setDraft(null);
      onJump(number);
    }
  }

  return <form className="page-jump" onSubmit={jump}>
    <label>Seite<input type="number" min={1} max={total || 1} inputMode="numeric" disabled={!total}
      value={draft ?? (total ? page : "")} onChange={(event) => setDraft(event.target.value)} required /></label>
    <span>von {total || "…"}</span>
    <button className="btn quiet" type="submit" disabled={!total}>Springen</button>
  </form>;
}
