"use client";

import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import type { Notification } from "@/lib/types";
import { Card } from "@/components/ui";

export default function NotificationsPage() {
  const [rows, setRows] = useState<Notification[]>([]);
  useEffect(() => { api<Notification[]>("/notifications").then(setRows).catch(console.error); }, []);
  return (
    <section>
      <h1 className="text-2xl font-bold">Notifications</h1>
      <p className="mb-5 text-sm text-muted">In-app notification queue with provider-ready channels.</p>
      <div className="grid gap-3">{rows.map((n) => <Card key={n.id} className="p-4"><div className="flex flex-wrap items-center justify-between gap-2"><div className="font-bold">{n.title}</div><span className="rounded-full bg-slate-100 px-2 py-1 text-xs font-bold text-muted">{n.channel} · {n.status}</span></div><p className="mt-2 text-sm text-muted">{n.message}</p></Card>)}</div>
    </section>
  );
}
