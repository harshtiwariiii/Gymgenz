import type { MetadataRoute } from "next";

/** Installable web app (Android "Add to home screen", desktop install). */
export default function manifest(): MetadataRoute.Manifest {
  return {
    id: "/",
    name: "GymFlow",
    short_name: "GymFlow",
    description: "Gym management, calorie and strength tracking",
    start_url: "/login?source=pwa",
    scope: "/",
    display: "standalone",
    orientation: "portrait",
    background_color: "#060708",
    theme_color: "#060708",
    lang: "en-IN",
    categories: ["business", "health", "fitness"],
    icons: [
      { src: "/icons/icon-192.png", sizes: "192x192", type: "image/png", purpose: "any" },
      { src: "/icons/icon-512.png", sizes: "512x512", type: "image/png", purpose: "any" },
      { src: "/icons/maskable-512.png", sizes: "512x512", type: "image/png", purpose: "maskable" },
      { src: "/icon.svg", sizes: "any", type: "image/svg+xml", purpose: "any" },
    ],
    shortcuts: [
      { name: "Check in", url: "/attendance", icons: [{ src: "/icons/icon-192.png", sizes: "192x192" }] },
      { name: "My card", url: "/me", icons: [{ src: "/icons/icon-192.png", sizes: "192x192" }] },
    ],
  };
}
