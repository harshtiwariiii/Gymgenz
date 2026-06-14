"use client";

import { useEffect, useState } from "react";
import { QrCode, LogIn } from "lucide-react";
import { api } from "@/lib/api";
import type { Member } from "@/lib/types";
import { Button, Card, Input } from "@/components/ui";

export default function AttendancePage() {
  const [members, setMembers] = useState<Member[]>([]);
  const [token, setToken] = useState("");
  const [message, setMessage] = useState("");
  useEffect(() => { api<Member[]>("/members").then((rows) => { setMembers(rows); setToken(rows[0]?.qr_token || ""); }).catch(console.error); }, []);
  async function checkIn() {
    const result = await api<{ id: string }>("/attendance/check-in", { method: "POST", body: JSON.stringify({ qr_token: token }) });
    setMessage(`Checked in attendance ${result.id.slice(0, 8)}`);
  }
  return (
    <section>
      <h1 className="text-2xl font-bold">Attendance</h1>
      <p className="mb-5 text-sm text-muted">QR attendance today, adapter-ready for RFID and biometrics later.</p>
      <div className="grid gap-4 lg:grid-cols-[360px_1fr]">
        <Card className="p-5"><QrCode className="mb-4 text-brand" size={42} /><label className="text-sm font-semibold">QR token<Input className="mt-2 font-mono text-xs" value={token} onChange={(e) => setToken(e.target.value)} /></label><Button className="mt-4 w-full" onClick={checkIn}><LogIn size={16} />Check in</Button>{message ? <div className="mt-3 rounded-md bg-teal-50 p-3 text-sm font-semibold text-brand">{message}</div> : null}</Card>
        <Card className="overflow-hidden"><table className="w-full text-left text-sm"><thead className="bg-slate-50 text-xs uppercase text-muted"><tr><th className="p-3">Member</th><th className="p-3">QR token</th><th className="p-3">Status</th></tr></thead><tbody>{members.map((m) => <tr key={m.id} className="border-t border-border"><td className="p-3 font-semibold">{m.name}</td><td className="p-3 font-mono text-xs">{m.qr_token}</td><td className="p-3">{m.status}</td></tr>)}</tbody></table></Card>
      </div>
    </section>
  );
}
