"use client";

import { useEffect, useState } from "react";
import { Plus, Search } from "lucide-react";
import { api } from "@/lib/api";
import type { Member } from "@/lib/types";
import { Button, Card, Input } from "@/components/ui";

export default function MembersPage() {
  const [members, setMembers] = useState<Member[]>([]);
  const [q, setQ] = useState("");
  const [error, setError] = useState("");

  async function load(search = "") {
    try {
      setMembers(await api<Member[]>(`/members${search ? `?q=${encodeURIComponent(search)}` : ""}`));
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not load members");
    }
  }

  useEffect(() => { load(); }, []);

  return (
    <section>
      <div className="mb-5 flex flex-wrap items-center justify-between gap-3">
        <div><h1 className="text-2xl font-bold">Members</h1><p className="text-sm text-muted">Search, track, and manage every gym member.</p></div>
        <Button><Plus size={16} />New member</Button>
      </div>
      <Card className="mb-4 p-4">
        <div className="flex gap-2"><Input placeholder="Search name, mobile, email" value={q} onChange={(e) => setQ(e.target.value)} /><Button onClick={() => load(q)}><Search size={16} />Search</Button></div>
      </Card>
      {error ? <Card className="mb-4 border-red-200 bg-red-50 p-4 text-red-700">{error}</Card> : null}
      <Card className="overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full min-w-[760px] text-left text-sm">
            <thead className="bg-slate-50 text-xs uppercase text-muted"><tr><th className="p-3">Name</th><th className="p-3">Mobile</th><th className="p-3">Email</th><th className="p-3">Join date</th><th className="p-3">Status</th><th className="p-3">QR token</th></tr></thead>
            <tbody>{members.map((m) => <tr key={m.id} className="border-t border-border"><td className="p-3 font-semibold">{m.name}</td><td className="p-3">{m.mobile_number}</td><td className="p-3">{m.email}</td><td className="p-3">{m.join_date}</td><td className="p-3"><span className="rounded-full bg-teal-50 px-2 py-1 text-xs font-bold text-brand">{m.status}</span></td><td className="p-3 font-mono text-xs">{m.qr_token.slice(0, 12)}</td></tr>)}</tbody>
          </table>
        </div>
      </Card>
    </section>
  );
}
