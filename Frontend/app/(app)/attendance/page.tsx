"use client";

import { useCallback, useEffect, useState } from "react";
import { LogIn, LogOut, QrCode } from "lucide-react";
import { api, post } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import type { Attendance, CheckInResult } from "@/lib/types";
import { Avatar } from "@/components/avatar";
import { Badge, Button, Card, ErrorBox, Input, PageHeader, Table, errorText } from "@/components/ui";

export default function AttendancePage() {
  const { t } = useI18n();
  const [token, setToken] = useState("");
  const [result, setResult] = useState<CheckInResult | null>(null);
  const [rows, setRows] = useState<Attendance[]>([]);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    try {
      setRows(await api<Attendance[]>("/attendance?limit=50"));
    } catch (e) {
      setError(errorText(e));
    }
  }, []);
  useEffect(() => { load(); }, [load]);

  async function checkIn(event: React.FormEvent) {
    event.preventDefault();
    try {
      // A USB/Bluetooth QR scanner types the token and presses Enter, so this form works as a kiosk.
      setResult(await post<CheckInResult>("/attendance/check-in", { qr_token: token.trim() }));
      setToken("");
      setError("");
      load();
    } catch (e) {
      setResult(null);
      setError(errorText(e));
    }
  }

  async function checkOut(id: string) {
    try {
      await post("/attendance/check-out", { attendance_id: id });
      load();
    } catch (e) {
      setError(errorText(e));
    }
  }

  return (
    <section>
      <PageHeader title={t("attendance.title")} sub={t("attendance.sub")} />
      <ErrorBox message={error} />
      <div className="grid gap-4 lg:grid-cols-[360px_1fr]">
        <Card className="p-5">
          <QrCode className="mb-4 text-brand" size={40} aria-hidden />
          <form onSubmit={checkIn} className="space-y-3">
            <Input autoFocus className="font-mono text-xs" placeholder="Scan QR or paste token" value={token} onChange={(e) => setToken(e.target.value)} aria-label="QR token" />
            <Button className="w-full" disabled={!token.trim()}><LogIn size={16} />Check in</Button>
          </form>
          {result ? (
            <div className="mt-4 rounded-md border border-border p-3">
              <div className="flex items-center gap-3">
                {/* A face to match against the person at the desk: a QR screenshot can be shared, a face can't. */}
                <Avatar name={result.member_name} photoId={result.member_photo_id} memberId={result.member_id} size={64} alt={result.member_photo_id ? `Photo of ${result.member_name}` : ""} />
                <div className="min-w-0">
                  <div className="text-lg font-bold">{result.member_name}</div>
                  <div className="mt-1 flex flex-wrap items-center gap-2 text-sm">
                    <Badge tone={result.membership_status === "active" ? "good" : "bad"}>{STATUS_TEXT[result.membership_status]}</Badge>
                    {result.expiry_date ? <span className="text-muted">until {result.expiry_date}</span> : null}
                  </div>
                </div>
              </div>
              {result.member_photo_id ? null : <p className="mt-2 text-xs text-muted">No photo yet. Add one in Members (with their OK) to match faces at check-in.</p>}
              {result.membership_status !== "active" ? <p className="mt-2 text-sm font-semibold text-red-400">{result.membership_status === "frozen" ? "Membership is on hold. Unfreeze it in Memberships if they're back." : result.membership_status === "not_started" ? "Their plan hasn't started yet." : "Ask for renewal before the workout."}</p> : null}
            </div>
          ) : null}
        </Card>
        <Card className="overflow-hidden">
          <Table head={[t("member"), "In", "Out", "Minutes", ""]}>
            {rows.map((r) => (
              <tr key={r.id} className="border-t border-border">
                <td className="p-3">
                  <div className="flex items-center gap-3">
                    <Avatar name={r.member_name ?? "?"} photoId={r.member_photo_id} memberId={r.member_id} size={32} />
                    <span className="font-semibold">{r.member_name ?? r.member_id.slice(0, 8)}</span>
                  </div>
                </td>
                <td className="p-3">{new Date(r.check_in_time).toLocaleString("en-IN", { dateStyle: "short", timeStyle: "short" })}</td>
                <td className="p-3">{r.auto_closed ? <span className="text-xs text-muted" title="Not checked out; closed at the end of the day">no check-out</span> : r.check_out_time ? new Date(r.check_out_time).toLocaleTimeString("en-IN", { timeStyle: "short" }) : "—"}</td>
                <td className="p-3">{r.duration_minutes ?? "—"}</td>
                <td className="p-3 text-right">{r.check_out_time ? null : <Button variant="ghost" className="h-8 px-2 text-xs" onClick={() => checkOut(r.id)}><LogOut size={14} />Check out</Button>}</td>
              </tr>
            ))}
          </Table>
        </Card>
      </div>
    </section>
  );
}

const STATUS_TEXT: Record<CheckInResult["membership_status"], string> = {
  active: "Membership active",
  expired: "Membership expired",
  none: "No membership",
  frozen: "Membership frozen",
  not_started: "Plan not started yet",
};
