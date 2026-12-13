"use client";

import { useEffect, useState } from "react";
import { allMembers } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import { useSession } from "@/lib/session";
import type { Member } from "@/lib/types";
import { Select } from "@/components/ui";

/**
 * Coaches (owner, trainer) pick which member they are coaching; if they train here too,
 * their own record comes first and is picked to start with. Members and receptionists
 * always work on their own record (the API refuses any other member_id).
 * Returns the member_id query value: "" for one's own record, the chosen id for coaches.
 */
export function useMemberChoice() {
  const { user } = useSession();
  const staff = user?.role.name === "gym_owner" || user?.role.name === "trainer";
  const selfId = user?.member_id ?? "";
  const [members, setMembers] = useState<Member[]>([]);
  const [memberId, setMemberId] = useState("");
  useEffect(() => {
    if (!staff) return;
    allMembers<Member>("status=active")
      .then((rows) => {
        const mine = rows.filter((r) => r.id === selfId);
        setMembers([...mine, ...rows.filter((r) => r.id !== selfId)]);
        setMemberId((current) => current || mine[0]?.id || rows[0]?.id || "");
      })
      .catch(() => setMembers([]));
  }, [staff, selfId]);
  return { staff, members, memberId, setMemberId, selfId, ready: !staff || !!memberId };
}

export function MemberPicker({ members, value, onChange, selfId }: { members: Member[]; value: string; onChange: (id: string) => void; selfId?: string }) {
  const { t } = useI18n();
  return (
    <div className="w-full sm:w-72">
      <Select aria-label={t("pickMember")} value={value} onChange={(e) => onChange(e.target.value)}>
        {members.length === 0 ? <option value="">{t("noData")}</option> : null}
        {members.map((m) => <option key={m.id} value={m.id}>{m.id === selfId ? `${t("you")} · ${m.name}` : `${m.name} · ${m.mobile_number}`}</option>)}
      </Select>
    </div>
  );
}

export const memberQuery = (memberId: string, prefix = "?") => (memberId ? `${prefix}member_id=${encodeURIComponent(memberId)}` : "");
