"use client";

import { useCallback, useEffect, useState } from "react";
import { Activity, Dumbbell, NotebookPen, Scale, Trophy } from "lucide-react";
import { useI18n } from "@/lib/i18n";
import { ErrorBox, PageHeader } from "@/components/ui";
import { MemberPicker, useMemberChoice } from "@/components/member-picker";
import { LogTab } from "@/components/strength/log-tab";
import { ProgressTab } from "@/components/strength/progress-tab";
import { RecordsTab } from "@/components/strength/records-tab";
import { BodyTab } from "@/components/strength/body-tab";

const TABS = [
  { id: "log", key: "strength.tab.log", icon: NotebookPen },
  { id: "progress", key: "strength.tab.progress", icon: Activity },
  { id: "records", key: "strength.tab.records", icon: Trophy },
  { id: "body", key: "strength.tab.body", icon: Scale },
] as const;
type TabId = (typeof TABS)[number]["id"];
const isTab = (v: string): v is TabId => TABS.some((t) => t.id === v);

export default function StrengthPage() {
  const { t } = useI18n();
  const { staff, members, memberId, setMemberId, selfId, ready } = useMemberChoice();
  const [tab, setTab] = useState<TabId>("log");
  const [version, setVersion] = useState(0);
  const [error, setError] = useState("");

  // The tab lives in the address (#progress), so links, refresh and Back keep it.
  useEffect(() => {
    const read = () => {
      const hash = window.location.hash.slice(1);
      setTab(isTab(hash) ? hash : "log");
    };
    read();
    window.addEventListener("hashchange", read);
    window.addEventListener("popstate", read);
    return () => {
      window.removeEventListener("hashchange", read);
      window.removeEventListener("popstate", read);
    };
  }, []);
  const open = (id: TabId) => {
    setError("");
    if (window.location.hash.slice(1) !== id) window.history.pushState(null, "", `#${id}`);
    setTab(id);
  };
  const changed = useCallback(() => {
    setError("");
    setVersion((v) => v + 1);
  }, []);

  return (
    <section>
      <PageHeader
        title={t("strength.title")}
        sub={tab === "log" ? undefined : t("strength.sub")} // on a phone, "Set done" must fit above the bottom bar
        action={staff ? <MemberPicker members={members} value={memberId} onChange={setMemberId} selfId={selfId} /> : null}
      />
      <div className="sticky top-0 z-20 -mx-4 mb-5 border-b border-border bg-canvas/90 px-4 backdrop-blur sm:mx-0 sm:rounded-xl sm:border sm:px-1.5">
        <div className="flex gap-1 py-1.5" role="tablist" aria-label={t("strength.title")}>
          {TABS.map(({ id, key, icon: Icon }) => (
            <button
              key={id}
              role="tab"
              id={`tab-${id}`}
              aria-selected={tab === id}
              aria-controls={`panel-${id}`}
              onClick={() => open(id)}
              className={`flex flex-1 items-center justify-center gap-2 rounded-xl px-2 py-2 text-[15px] font-semibold transition sm:flex-none sm:px-3.5 ${tab === id ? "bg-brand text-brand-ink" : "text-soft hover:bg-white/5 hover:text-ink"}`}
            >
              <Icon size={16} className="hidden sm:block" aria-hidden />
              {t(key)}
            </button>
          ))}
        </div>
      </div>
      <ErrorBox message={error} />
      {!ready ? (
        <p className="flex items-center gap-2 text-[15px] text-muted"><Dumbbell size={16} aria-hidden />{members.length ? "Loading…" : "Add a member first, then track their training here."}</p>
      ) : (
        <div role="tabpanel" id={`panel-${tab}`} aria-labelledby={`tab-${tab}`}>
          {tab === "log" ? <LogTab memberId={memberId} staff={staff} version={version} onChanged={changed} onError={setError} /> : null}
          {tab === "progress" ? <ProgressTab memberId={memberId} version={version} onError={setError} /> : null}
          {tab === "records" ? <RecordsTab memberId={memberId} version={version} onError={setError} onStart={() => open("log")} /> : null}
          {tab === "body" ? <BodyTab memberId={memberId} version={version} onChanged={changed} onError={setError} /> : null}
        </div>
      )}
    </section>
  );
}
