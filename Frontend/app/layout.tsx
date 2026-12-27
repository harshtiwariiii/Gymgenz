import type { Metadata, Viewport } from "next";
import "./globals.css";
import { I18nProvider } from "@/lib/i18n";
import { anek } from "@/lib/fonts";
import { SITE } from "@/lib/site";
import { ServiceWorkerRegister } from "@/components/sw-register";

const description = "Gym software for small-city gyms in India: members, renewals, UPI and dues, WhatsApp reminders, QR check-in, GST invoices, calorie and strength trackers.";


export const metadata: Metadata = {
  metadataBase: new URL(SITE.url),
  title: { default: "GymFlow", template: "%s · GymFlow" },
  description,
  applicationName: "GymFlow",
  appleWebApp: { capable: true, title: "GymFlow", statusBarStyle: "black-translucent" },
  formatDetection: { telephone: false },
  icons: { icon: [{ url: "/icon.svg", type: "image/svg+xml" }, { url: "/icons/icon-192.png", sizes: "192x192", type: "image/png" }], apple: "/icons/apple-touch-icon.png" },
  openGraph: { type: "website", siteName: "GymFlow", title: "GymFlow · Gym software for small-city gyms", description, locale: "en_IN", images: [{ url: "/icons/icon-512.png", width: 512, height: 512, alt: "GymFlow" }] },
  twitter: { card: "summary", title: "GymFlow", description },
};

export const viewport: Viewport = { themeColor: "#07070A", colorScheme: "dark", width: "device-width", initialScale: 1, viewportFit: "cover" };

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className="bg-canvas">
      <body className={`${anek.className} bg-canvas text-ink`}>
        <I18nProvider>
          {children}
        </I18nProvider>
        <ServiceWorkerRegister />
      </body>
    </html>
  );
}
