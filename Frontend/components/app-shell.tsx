"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { Apple, BarChart3, Bell, Building2, CircleUser, ClipboardList, CreditCard, Dumbbell, Clock, IdCard, LayoutDashboard, Loader2, LogOut, Menu, QrCode, Settings, UserPlus, Users, X } from "lucide-react";
import { logout as endSession, patch } from "@/lib/api";
import { hasSavedLanguage, useI18n } from "@/lib/i18n";
import { homeFor, useSession } from "@/lib/session";
import type { Role } from "@/lib/types";
import { Avatar } from "@/components/avatar";
import { LogoMark } from "@/components/logo";
import { cn } from "@/components/ui";

/** selfOnly: roles that see the page only once they train here (own member record). */
type NavItem = { href: string; key: Parameters<ReturnType<typeof useI18n>["t"]>[0]; icon: typeof Users; roles: Role[]; selfOnly?: Role[] };

const NAV: NavItem[] = [
  { href: "/admin", key: "nav.admin", icon: Building2, roles: ["super_admin"] },
  { href: "/dashboard", key: "nav.dashboard", icon: LayoutDashboard, roles: ["gym_owner", "receptionist", "trainer"] },
  { href: "/members", key: "nav.members", icon: Users, roles: ["gym_owner", "receptionist", "trainer"] },
  { href: "/attendance", key: "nav.attendance", icon: QrCode, roles: ["gym_owner", "receptionist", "trainer"] },
  { href: "/joining", key: "nav.joining", icon: UserPlus, roles: ["gym_owner", "receptionist"] },
  { href: "/payments", key: "nav.payments", icon: CreditCard, roles: ["gym_owner", "receptionist"] },
  { href: "/memberships", key: "nav.memberships", icon: ClipboardList, roles: ["gym_owner", "receptionist", "trainer"] },
  { href: "/notifications", key: "nav.notifications", icon: Bell, roles: ["gym_owner", "receptionist", "trainer"] },
  { href: "/staff", key: "nav.staff", icon: Clock, roles: ["gym_owner", "receptionist", "trainer"] },
  { href: "/me", key: "nav.me", icon: IdCard, roles: ["member"] },
  { href: "/pay", key: "nav.pay", icon: CreditCard, roles: ["member"] },
  { href: "/nutrition", key: "nav.nutrition", icon: Apple, roles: ["gym_owner", "trainer", "member", "receptionist"], selfOnly: ["receptionist"] },
  { href: "/strength", key: "nav.strength", icon: Dumbbell, roles: ["gym_owner", "trainer", "member", "receptionist"], selfOnly: ["receptionist"] },
  { href: "/reports", key: "nav.reports", icon: BarChart3, roles: ["gym_owner"] },
  { href: "/settings", key: "nav.settings", icon: Settings, roles: ["gym_owner"] },
  { href: "/account", key: "nav.account", icon: CircleUser, roles: ["super_admin", "gym_owner", "receptionist", "trainer", "member"] }
];

// Pages reached from other pages (not in the menu) that a role may still open.
const HIDDEN: { href: string; roles: Role[] }[] = [{ href: "/invoices", roles: ["gym_owner", "receptionist"] }];

// The bottom bar on phones: the pages each role opens all day.
const TABS: Record<Role, string[]> = {
  super_admin: ["/admin", "/account"],
  gym_owner: ["/dashboard", "/attendance", "/members", "/payments"],
  receptionist: ["/dashboard", "/attendance", "/members", "/payments"],
  trainer: ["/attendance", "/members", "/strength", "/staff"],
  member: ["/me", "/strength", "/nutrition", "/pay"],
};

const matches = (pathname: string, href: string) => pathname === href || pathname.startsWith(`${href}/`);

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const { user, loading, reload } = useSession();
  const { t, lang, setLang } = useI18n();
  const [open, setOpen] = useState(false);
  const [leaving, setLeaving] = useState(false);

  useEffect(() => {
    if (!loading && !user) router.replace("/login");
  }, [loading, user, router]);

  // Language: the person's own choice (saved on their login, so it follows them to a new
  // phone) wins, then this device's, then the gym's. Applied once per change of the login's
  // value, so a switch made here isn't undone while it is being saved.
  const appliedLanguage = useRef<string | null>(null);
  useEffect(() => {
    if (!user) return;
    const wanted = user.language ?? (hasSavedLanguage() ? null : user.gym?.language ?? null);
    const key = `${user.id}:${wanted}`;
    if (!wanted || appliedLanguage.current === key) return;
    appliedLanguage.current = key;
    if (wanted !== lang) setLang(wanted);
  }, [user, lang, setLang]);

  function switchLanguage() {
    const next = lang === "en" ? "hi" : "en";
    setLang(next);
    patch("/account", { language: next }).then(reload).catch(() => undefined);
  }

  const role = user?.role.name;
  const items = NAV.filter((item) => role && item.roles.includes(role) && (!item.selfOnly?.includes(role) || !!user?.member_id));

  const allowed = !!role && [...items, ...HIDDEN.filter((h) => h.roles.includes(role))].some((i) => matches(pathname, i.href));
  useEffect(() => {
    if (role && !allowed) router.replace(homeFor(role));
  }, [role, allowed, router]);

  useEffect(() => setOpen(false), [pathname]);

  // A page this role can't open isn't drawn while the redirect happens, so it doesn't
  // ask the API for data the role may not see.
  if (loading || !user || !allowed) {
    return (
      <div className="grid min-h-screen place-items-center bg-canvas">
        <div className="flex flex-col items-center gap-4 text-sm text-muted">
          <LogoMark size={44} className="animate-pulse" />
          {t("loading")}
        </div>
      </div>
    );
  }

  async function logout() {
    setLeaving(true);
    await endSession();
    window.location.href = "/login";
  }

  // Phones get a bottom tab bar with the role's main pages; the rest stay in the menu.
  const tabs = role ? TABS[role].flatMap((href) => items.find((i) => i.href === href) ?? []) : [];

  return (
    <div className="min-h-screen bg-canvas">
      {open ? <div className="fixed inset-0 z-30 bg-black/60 backdrop-blur-sm md:hidden" onClick={() => setOpen(false)} aria-hidden /> : null}
      <aside className={cn("fixed inset-y-0 left-0 z-40 flex w-64 flex-col border-r border-white/[0.06] bg-[#0E0E12] px-3 py-4 transition-transform print:hidden", open ? "translate-x-0" : "-translate-x-full md:translate-x-0")} aria-label="Menu">
        <div className="mb-5 flex items-center gap-3 px-2">
          <LogoMark size={38} />
          <div className="min-w-0">
            <div className="text-base font-bold tracking-tight text-ink">GymFlow</div>
            <div className="truncate text-xs font-medium text-muted">{user.gym?.name ?? t("role.super_admin")}</div>
          </div>
          <button className="ml-auto rounded-lg p-1.5 text-muted hover:bg-white/5 hover:text-ink md:hidden" onClick={() => setOpen(false)} aria-label="Close menu"><X size={18} /></button>
        </div>
        <nav className="flex-1 space-y-0.5 overflow-y-auto">
          {items.map((item) => {
            const active = matches(pathname, item.href);
            const Icon = item.icon;
            return (
              <Link
                key={item.href}
                href={item.href}
                aria-current={active ? "page" : undefined}
                className={cn(
                  "group relative flex h-11 items-center gap-3 rounded-xl px-3 text-[15px] font-semibold transition",
                  active ? "bg-raised text-ink" : "text-soft hover:bg-white/[0.05] hover:text-ink"
                )}
              >
                <Icon size={19} className={active ? "text-ember" : undefined} aria-hidden />
                <span className="pt-[3px]">{t(item.key)}</span>
              </Link>
            );
          })}
        </nav>
        <div className="mt-3 rounded-2xl bg-panel p-3">
          <div className="flex items-center gap-3">
            <Avatar name={user.name} photoId={user.photo_id} size={36} />
            <div className="min-w-0">
              <div className="truncate text-sm font-semibold text-ink">{user.name}</div>
              <div className="text-xs text-muted">{role ? t(`role.${role}`) : ""}</div>
            </div>
          </div>
          <button onClick={logout} disabled={leaving} className="mt-3 flex h-9 w-full items-center justify-center gap-2 rounded-full bg-raised pt-[2px] text-sm font-semibold text-soft transition hover:bg-red-500/10 hover:text-red-300 disabled:opacity-60">
            {leaving ? <Loader2 size={15} className="animate-spin" /> : <LogOut size={15} />}{t("signOut")}
          </button>
        </div>
      </aside>

      <div className="md:pl-64 print:pl-0">
        <header className="sticky top-0 z-20 flex h-14 items-center gap-3 border-b border-white/[0.06] bg-canvas/80 px-4 backdrop-blur-xl md:h-16 md:px-8 print:hidden">
          <button className="rounded-lg border border-border p-2 text-ink md:hidden" onClick={() => setOpen(true)} aria-label="Open menu"><Menu size={18} /></button>
          <div className="min-w-0 md:hidden"><div className="truncate text-sm font-semibold text-ink">{user.gym?.name ?? "GymFlow"}</div></div>
          <div className="hidden min-w-0 md:block">
            <div className="truncate text-sm font-semibold text-ink">{user.name}</div>
            <div className="text-xs text-muted">{role ? t(`role.${role}`) : ""}{user.gym ? `, ${user.gym.name}` : ""}</div>
          </div>
          <button
            className="ml-auto h-10 rounded-full bg-raised px-4 pt-[3px] text-sm font-semibold text-ink transition hover:bg-[#33333B]"
            onClick={switchLanguage}
            aria-label={lang === "en" ? "Switch to Hindi" : "Switch to English"}
          >
            {t("language")}
          </button>
          <Link href="/account" aria-label={t("nav.account")} className="rounded-full outline-offset-2 transition hover:opacity-90">
            <Avatar name={user.name} photoId={user.photo_id} size={34} />
          </Link>
        </header>
        <main className="px-4 pb-28 pt-6 md:px-8 md:pb-10 print:p-0">{children}</main>
      </div>

      <nav className="fixed inset-x-0 bottom-0 z-20 grid border-t border-white/[0.08] bg-[#0E0E12]/95 pb-[env(safe-area-inset-bottom)] backdrop-blur-xl md:hidden print:hidden" style={{ gridTemplateColumns: `repeat(${tabs.length + 1}, minmax(0, 1fr))` }} aria-label="Quick">
        {tabs.map((item) => {
          const active = matches(pathname, item.href);
          const Icon = item.icon;
          return (
            <Link key={item.href} href={item.href} aria-current={active ? "page" : undefined} className={cn("flex h-16 flex-col items-center justify-center gap-1 text-[13px] font-semibold", active ? "text-white" : "text-muted")}>
              <Icon size={21} className={active ? "text-ember" : undefined} aria-hidden />
              <span className="max-w-full truncate px-1">{t(item.href === "/staff" ? "nav.staffShort" : item.key)}</span>
            </Link>
          );
        })}
        <button onClick={() => setOpen(true)} className="flex h-16 flex-col items-center justify-center gap-1 text-[13px] font-semibold text-muted">
          <Menu size={20} />
          <span>{t("more")}</span>
        </button>
      </nav>
    </div>
  );
}
