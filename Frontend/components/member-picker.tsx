"use client";

import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import { isStaff, useSession } from "@/lib/session";
import type { Member } from "@/lib/types";
import { Select } from "@/components/ui";

/**
 * Staff pick which member they are coaching; a member always works on their own record
 * (the API returns 404 for any other member_id).
 * Returns the member_id query value: "" for the member role, the chosen id for staff.
 */
export function useMemberChoice() {
  const { user } = useSession();
  const staff = isStaff(user?.role.name);
  const [members, setMembers] = useState<Member[]>([]);
  const [memberId, setMemberId] = useState("");
  useEffect(() => {
    if (!staff) return;
    api<Member[]>("/members?status=active&limit=200")
      .then((rows) => {
        setMembers(rows);
        setMemberId((current) => current || rows[0]?.id || "");
      })
      .catch(() => setMembers([]));
  }, [staff]);
  return { staff, members, memberId, setMemberId, ready: !staff || !!memberId };
}

export function MemberPicker({ members, value, onChange }: { members: Member[]; value: string; onChange: (id: string) => void }) {
  const { t } = useI18n();
  return (
    <div className="w-full sm:w-72">
      <Select aria-label={t("pickMember")} value={value} onChange={(e) => onChange(e.target.value)}>
        {members.length === 0 ? <option value="">{t("noData")}</option> : null}
        {members.map((m) => <option key={m.id} value={m.id}>{m.name} · {m.mobile_number}</option>)}
      </Select>
    </div>
  );
}

export const memberQuery = (memberId: string, prefix = "?") => (memberId ? `${prefix}member_id=${encodeURIComponent(memberId)}` : "");
