"use client";

import { useState } from "react";
import { API_BASE } from "@/lib/api";
import { cn } from "@/components/ui";

export function initialsOf(name: string) {
  return name.split(/\s+/).filter(Boolean).slice(0, 2).map((w) => w[0]?.toUpperCase()).join("") || "?";
}

/**
 * A person's photo, or their initials when they haven't added one (it's optional).
 * The photo id is in the URL, so a new photo is a new URL and the browser cache never
 * shows an old one. Pass memberId when staff look at a member's photo.
 */
export function Avatar({ name, photoId, memberId, size = 36, className, alt = "" }: {
  name: string;
  photoId?: string | null;
  memberId?: string;
  size?: number;
  className?: string;
  alt?: string;
}) {
  const [broken, setBroken] = useState<string | null>(null);
  const variant = size > 96 ? "full" : "thumb";
  const src = photoId
    ? memberId
      ? `${API_BASE}/members/${encodeURIComponent(memberId)}/photo?size=${variant}&v=${photoId}`
      : `${API_BASE}/account/photo?size=${variant}&v=${photoId}`
    : null;
  const box = { width: size, height: size };
  if (src && broken !== src) {
    return (
      // next/image can't send the session cookie to the API's origin; a plain img can.
      // eslint-disable-next-line @next/next/no-img-element
      <img src={src} alt={alt} width={size} height={size} style={box} onError={() => setBroken(src)}
        className={cn("shrink-0 rounded-full bg-raised object-cover ring-1 ring-white/10", className)} />
    );
  }
  return (
    <span style={{ ...box, fontSize: Math.max(11, Math.round(size * 0.36)) }} aria-hidden={alt ? undefined : true} role={alt ? "img" : undefined} aria-label={alt || undefined}
      className={cn("flex shrink-0 select-none items-center justify-center rounded-full bg-gradient-to-br from-brand to-accent font-bold text-brand-ink", className)}>
      {initialsOf(name)}
    </span>
  );
}
