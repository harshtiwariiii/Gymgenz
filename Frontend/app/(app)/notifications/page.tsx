"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { Check, MessageCircle } from "lucide-react";
import { api, patch } from "@/lib/api";
import { dayOf } from "@/lib/home";
import { useI18n, useWords } from "@/lib/i18n";
import { useSession } from "@/lib/session";
import type { Notification } from "@/lib/types";
import { List, ListRow, Loading } from "@/components/list";
import { Button, Card, Chips, ErrorBox, PageHeader, buttonClass, errorText } from "@/components/ui";

const words = {
  en: {
    which: "Which reminders", pending: "To send", sent: "Sent", dismissed: "Skipped", done: "Mark as sent", skip: "Skip", whatsapp: "Open in WhatsApp", noConsent: "They haven't agreed to WhatsApp messages. Tell them at the desk.",
    none: "Nothing to send.", how: "GymFlow writes a reminder every day for plans that end in 7, 3 or 1 days, plans that just ended, money still due, and members who stopped coming. You open WhatsApp and press send; GymFlow never sends by itself.", empty: "Nothing here yet.",
  },
  hi: {
    which: "कौन से रिमाइंडर", pending: "भेजने हैं", sent: "भेज दिए", dismissed: "छोड़ दिए", done: "भेज दिया", skip: "छोड़ें", whatsapp: "WhatsApp में खोलें", noConsent: "इन्होंने WhatsApp मैसेज के लिए हाँ नहीं कहा है। डेस्क पर बताएँ।",
    none: "अभी कुछ नहीं भेजना है।", how: "GymFlow रोज़ रिमाइंडर लिखता है: जिनका प्लान 7, 3 या 1 दिन में खत्म होगा, जिनका अभी खत्म हुआ, जिनके पैसे बाकी हैं, और जिन्होंने आना बंद कर दिया। आप WhatsApp खोलकर भेजते हैं, GymFlow खुद कुछ नहीं भेजता।", empty: "अभी कुछ नहीं है।",
  },
};
type Status = "pending" | "sent" | "dismissed";

export default function NotificationsPage() {
  const { t, lang } = useI18n();
  const w = useWords(words);
  const zone = useSession().user?.gym?.timezone;
  const [rows, setRows] = useState<Notification[] | null>(null);
  const [status, setStatus] = useState<Status>("pending");
  const [error, setError] = useState("");

  const load = useCallback(() => { api<Notification[]>(`/notifications?limit=100&status=${status}`).then(setRows).catch((e) => setError(errorText(e))); }, [status]);
  useEffect(() => { load(); }, [load]);

  async function mark(id: string, next: Status) {
    try {
      await patch(`/notifications/${id}`, { status: next });
      load();
    } catch (e) {
      setError(errorText(e));
    }
  }

  return (
    <section className="max-w-3xl">
      <PageHeader title={t("notifications.title")} sub={t("notifications.sub")} />
      <ErrorBox message={error} />
      <Chips className="mb-3" label={w("which")} value={status} onChange={(s) => { setStatus(s); setRows(null); }} options={(["pending", "sent", "dismissed"] as const).map((s) => ({ value: s, label: w(s) }))} />
      <Card className="px-4 py-1">
        {rows === null ? (error ? null : <Loading rows={4} />) : rows.length === 0 ? <p className="py-4 text-[17px] font-semibold">{status === "pending" ? w("none") : w("empty")}</p> : (
          <List>
            {rows.map((n) => (
              <ListRow
                key={n.id}
                title={n.member_id ? <Link href={`/members/${n.member_id}`} className="hover:underline">{n.title}</Link> : n.title}
                sub={<><span className="whitespace-pre-line">{n.message}</span>{n.created_at ? <span className="mt-1 block text-muted">{dayOf(n.created_at, lang, zone)}</span> : null}</>}
              >
                {status === "pending" ? (
                  <div className="mt-3 flex flex-wrap items-center gap-2">
                    {n.whatsapp_link ? <a href={n.whatsapp_link} target="_blank" rel="noreferrer" className={buttonClass()}><MessageCircle size={16} aria-hidden />{w("whatsapp")}</a>
                      : n.channel === "whatsapp" ? <span className="w-full text-sm leading-[18px] text-muted">{w("noConsent")}</span> : null}
                    <Button variant="ghost" onClick={() => mark(n.id, "sent")}><Check size={16} aria-hidden />{w("done")}</Button>
                    <Button variant="ghost" onClick={() => mark(n.id, "dismissed")}>{w("skip")}</Button>
                  </div>
                ) : null}
              </ListRow>
            ))}
          </List>
        )}
      </Card>
      <p className="mt-4 text-[15px] leading-5 text-muted">{w("how")}</p>
    </section>
  );
}
