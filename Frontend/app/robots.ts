import type { MetadataRoute } from "next";
import { SITE } from "@/lib/site";

/** The website is public; the signed-in app is not worth crawling. */
export default function robots(): MetadataRoute.Robots {
  const app = ["/dashboard", "/members", "/memberships", "/attendance", "/payments", "/invoices", "/notifications", "/nutrition", "/strength", "/settings", "/admin", "/reports", "/staff", "/joining", "/join", "/pay", "/me", "/account", "/reset-password"];
  return { rules: [{ userAgent: "*", allow: "/", disallow: app }], sitemap: `${SITE.url}/sitemap.xml` };
}
