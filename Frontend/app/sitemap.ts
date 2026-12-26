import type { MetadataRoute } from "next";
import { SITE } from "@/lib/site";

export default function sitemap(): MetadataRoute.Sitemap {
  const pages = ["", ...(SITE.pricingEnabled ? ["/pricing"] : []), ...(SITE.signupEnabled ? ["/signup"] : []), "/contact", "/privacy", "/terms", "/delete-account"];
  return pages.map((path) => ({ url: `${SITE.url}${path || "/"}`, changeFrequency: path === "" ? "weekly" : "monthly", priority: path === "" ? 1 : 0.6 }));
}
