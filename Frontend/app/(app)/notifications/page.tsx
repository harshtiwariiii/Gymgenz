"use client";

import { useCallback, useEffect, useState } from "react";
import { Check, MessageCircle } from "lucide-react";
import { api, patch } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import type { Notification } from "@/lib/types";
import { Badge, Button, Card, ErrorBox, PageHeader, Select, errorText } from "@/components/ui";

export default function NotificationsPage() {
  const { t } = useI18n();
  const [rows, setRows] = useState<Notification[]>([]);
  const [status, setStatus] = useState("pending");
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    try {
      setRows(await api<Notification[]>(`/notifications?limit=100${status ? `&status=${status}` : ""}`));
    } catch (e) {
      setError(errorText(e));
    }
  }, [status]);
  useEffect(() => { load(); }, [load]);

  async function mark(id: string, next: string) {
    try {
      await patch(`/notifications/${id}`, { status: next });
      load();
    } catch (e) {
      setError(errorText(e));
    }
  }

  return (
    <section>
      <PageHeader
        title={t("notifications.title")}
        sub={t("notifications.sub")}
        action={
          <Select className="w-40" value={status} onChange={(e) => setStatus(e.target.value)} aria-label="Status">
            <option value="pending">Pending</option><option value="sent">Sent</option><option value="dismissed">Dismissed</option><option value="">All</option>
          </Select>
        }
      />
      <ErrorBox message={error} />
      {rows.length === 0 ? <p className="text-sm text-muted">{t("noData")} The daily job adds reminders 7, 3 and 1 days before a membership ends.</p> : null}
      <div className="grid gap-3">
        {rows.map((n) => (
          <Card key={n.id} className="p-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="font-bold">{n.title}</div>
              <div className="flex gap-1"><Badge>{n.channel}</Badge><Badge tone={n.status === "sent" ? "good" : n.status === "failed" ? "bad" : "neutral"}>{n.status}</Badge></div>
            </div>
            <p className="mt-2 text-sm text-muted">{n.message}</p>
            {n.status === "pending" ? (
              <div className="mt-3 flex flex-wrap gap-2">
                {n.whatsapp_link ? (
                  <a href={n.whatsapp_link} target="_blank" rel="noreferrer" onClick={() => mark(n.id, "sent")} className="inline-flex h-9 items-center gap-2 rounded-md bg-[#128C7E] px-3 text-sm font-semibold text-white">
                    <MessageCircle size={16} />WhatsApp
                  </a>
                ) : <span className="text-xs text-muted">No WhatsApp consent: tell them at the desk.</span>}
                <Button variant="ghost" className="h-9" onClick={() => mark(n.id, "sent")}><Check size={16} />Mark sent</Button>
                <Button variant="ghost" className="h-9" onClick={() => mark(n.id, "dismissed")}>Dismiss</Button>
              </div>
            ) : null}
          </Card>
        ))}
      </div>
    </section>
  );
}
