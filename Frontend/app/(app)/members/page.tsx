"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { ChevronRight, FileSpreadsheet, Plus, Search } from "lucide-react";
import { api } from "@/lib/api";
import { useI18n, useWords } from "@/lib/i18n";
import { useSession } from "@/lib/session";
import type { Member } from "@/lib/types";
import { Avatar } from "@/components/avatar";
import { List, Loading } from "@/components/list";
import { MemberForm } from "@/components/member-form";
import { Badge, Button, Card, Chips, ErrorBox, Input, PageHeader, SectionTitle, buttonClass, errorText } from "@/components/ui";

const words = {
  en: { find: "Name, mobile or email", status: "Which members", active: "Active", inactive: "Inactive", archived: "Archived", excel: "Bring from Excel", none: "No member found.", empty: "No members yet.", emptyText: "Add the first one, or bring your whole list from Excel.", more: "Show more", staff: "Staff", erased: "Data deleted", asked: "Asked to delete data" },
  hi: { find: "नाम, मोबाइल या ईमेल", status: "कौन से सदस्य", active: "एक्टिव", inactive: "इनएक्टिव", archived: "पुराने", excel: "Excel से लाएँ", none: "कोई सदस्य नहीं मिला।", empty: "अभी कोई सदस्य नहीं है।", emptyText: "पहला सदस्य जोड़ें, या Excel से पूरी सूची एक साथ लाएँ।", more: "और देखें", staff: "स्टाफ", erased: "डेटा हटाया गया", asked: "डेटा हटाने को कहा है" },
};
type Status = "active" | "inactive" | "archived";
const PAGE = 50;

export default function MembersPage() {
  const { t } = useI18n();
  const w = useWords(words);
  const router = useRouter();
  const role = useSession().user?.role.name;
  const canEdit = role === "gym_owner" || role === "receptionist";
  const [rows, setRows] = useState<Member[] | null>(null);
  const [full, setFull] = useState(false); // the last page came back full, so there may be more
  const [q, setQ] = useState("");
  const [status, setStatus] = useState<Status>("active");
  const [adding, setAdding] = useState(false);
  const [error, setError] = useState("");
  const query = q.trim();
  const url = `/members?status=${status}&limit=${PAGE}${query ? `&q=${encodeURIComponent(query)}` : ""}`;

  useEffect(() => {
    let latest = true;
    const timer = setTimeout(() => {
      api<Member[]>(url).then((page) => { if (latest) { setRows(page); setFull(page.length === PAGE); setError(""); } }).catch((e) => { if (latest) setError(errorText(e)); });
    }, query ? 200 : 0);
    return () => { latest = false; clearTimeout(timer); };
  }, [url, query]);

  async function more() {
    try {
      const page = await api<Member[]>(`${url}&offset=${rows?.length ?? 0}`);
      setRows((all) => [...(all ?? []), ...page]);
      setFull(page.length === PAGE);
    } catch (e) {
      setError(errorText(e));
    }
  }

  return (
    <section className="max-w-4xl">
      <PageHeader title={t("members.title")} sub={t("members.sub")} action={canEdit ? (
        <div className="flex flex-wrap gap-2">
          <Button onClick={() => setAdding(!adding)} aria-expanded={adding}><Plus size={16} aria-hidden />{t("members.new")}</Button>
          {role === "gym_owner" ? <Link href="/members/import" className={buttonClass("ghost")}><FileSpreadsheet size={16} aria-hidden />{w("excel")}</Link> : null}
        </div>
      ) : null} />
      <ErrorBox message={error} />
      {adding ? <Card className="mb-4 p-4"><MemberForm onCancel={() => setAdding(false)} onSaved={(m) => router.push(`/members/${m.id}?new=1`)} /></Card> : null}
      <div className="relative mb-3">
        <Search size={18} className="pointer-events-none absolute left-3.5 top-[15px] text-muted" aria-hidden />
        <Input type="search" autoComplete="off" className="pl-10" placeholder={w("find")} aria-label={w("find")} value={q} onChange={(e) => setQ(e.target.value)} />
      </div>
      <Chips className="mb-3" label={w("status")} value={status} onChange={setStatus} options={(["active", "inactive", "archived"] as const).map((s) => ({ value: s, label: w(s) }))} />
      <Card className="px-4 py-1">
        {rows === null ? (error ? null : <Loading rows={6} />) : rows.length === 0 ? (
          <div className="py-4">
            <SectionTitle>{query || status !== "active" ? w("none") : w("empty")}</SectionTitle>
            {!query && status === "active" && canEdit ? <p className="text-[15px] leading-5 text-soft">{w("emptyText")}</p> : null}
          </div>
        ) : (
          <List>
            {rows.map((m) => (
              <li key={m.id}>
                <Link href={`/members/${m.id}`} className="group flex min-h-16 items-center gap-3 py-2.5">
                  <Avatar name={m.name} photoId={m.photo_id} memberId={m.id} size={44} />
                  <span className="min-w-0 flex-1">
                    <span className="block break-words text-[17px] font-semibold leading-[22px] group-hover:underline">{m.name}</span>
                    <span className="block truncate text-[15px] leading-5 text-soft">{[m.mobile_number, m.email].filter(Boolean).join(", ")}</span>
                  </span>
                  {m.erased_at ? <Badge>{w("erased")}</Badge> : m.erasure_requested_at ? <Badge tone="warn">{w("asked")}</Badge> : m.staff_login ? <Badge>{w("staff")}</Badge> : null}
                  <ChevronRight size={18} className="flex-none text-muted" aria-hidden />
                </Link>
              </li>
            ))}
          </List>
        )}
      </Card>
      {full ? <Button variant="ghost" className="mt-3 w-full" onClick={more}>{w("more")}</Button> : null}
    </section>
  );
}
