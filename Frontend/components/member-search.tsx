"use client";

import { useEffect, useId, useState } from "react";
import { Search } from "lucide-react";
import { api } from "@/lib/api";
import { useWords } from "@/lib/i18n";
import type { Member } from "@/lib/types";
import { Avatar } from "@/components/avatar";
import { Input, errorText } from "@/components/ui";

const words = {
  en: { label: "Find a member", place: "Name or mobile number", none: "No active member matches “{q}”.", choose: "Choose {name}" },
  hi: { label: "सदस्य खोजें", place: "नाम या मोबाइल नंबर", none: "“{q}” नाम या नंबर का कोई एक्टिव सदस्य नहीं मिला।", choose: "{name} को चुनें" },
};

/** Type two letters or a few digits, tap the person. Searches on the server, so it stays quick with thousands of members. */
export function MemberSearch({ onPick, autoFocus, label }: { onPick: (member: Member) => void; autoFocus?: boolean; label?: string }) {
  const w = useWords(words);
  const listId = useId();
  const [q, setQ] = useState("");
  const [found, setFound] = useState<{ q: string; rows: Member[] } | null>(null);
  const [error, setError] = useState("");
  const query = q.trim();

  useEffect(() => {
    if (query.length < 2) return;
    let latest = true; // a slow answer for "Ra" must not replace the one for "Ravi"
    const timer = setTimeout(() => {
      api<Member[]>(`/members?status=active&limit=6&q=${encodeURIComponent(query)}`)
        .then((rows) => { if (latest) { setFound({ q: query, rows }); setError(""); } })
        .catch((e) => { if (latest) setError(errorText(e)); });
    }, 200);
    return () => { latest = false; clearTimeout(timer); };
  }, [query]);

  const rows = query.length >= 2 ? found?.rows ?? [] : [];
  const pick = (m: Member) => { setQ(""); setFound(null); onPick(m); };

  return (
    <div>
      <div className="relative">
        <Search size={18} className="pointer-events-none absolute left-3.5 top-[15px] text-muted" aria-hidden />
        <Input
          type="search" autoComplete="off" autoFocus={autoFocus} className="pl-10" value={q} placeholder={w("place")} aria-label={label ?? w("label")} aria-controls={listId}
          onChange={(e) => setQ(e.target.value)}
          onKeyDown={(e) => { if (e.key === "Enter") { e.preventDefault(); if (rows.length === 1 && found?.q === query) pick(rows[0]); } }}
        />
      </div>
      <ul id={listId} aria-live="polite">
        {rows.map((m) => (
          <li key={m.id}>
            <button type="button" onClick={() => pick(m)} aria-label={w("choose", { name: m.name })} className="mt-2 flex min-h-14 w-full items-center gap-3 rounded-xl bg-raised px-3 text-left transition hover:bg-[#33333B]">
              <Avatar name={m.name} photoId={m.photo_id} memberId={m.id} size={36} />
              <span className="min-w-0">
                <span className="block truncate text-base font-semibold leading-5">{m.name}</span>
                <span className="block text-sm leading-[18px] text-soft">{m.mobile_number}</span>
              </span>
            </button>
          </li>
        ))}
        {query.length >= 2 && found?.q === query && rows.length === 0 ? <li className="pt-3 text-[15px] text-soft">{w("none", { q: query })}</li> : null}
      </ul>
      {error ? <p role="alert" className="pt-2 text-[15px] text-red-300">{error}</p> : null}
    </div>
  );
}
