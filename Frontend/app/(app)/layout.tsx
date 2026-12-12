import { AppShell } from "@/components/app-shell";
import { SessionProvider } from "@/lib/session";

// Only the signed-in app asks the API who is signed in; the public website never does.
export default function ProtectedLayout({ children }: { children: React.ReactNode }) {
  return (
    <SessionProvider>
      <AppShell>{children}</AppShell>
    </SessionProvider>
  );
}
