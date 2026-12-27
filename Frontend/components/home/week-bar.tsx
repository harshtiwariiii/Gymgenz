"use client";

import { useEffect, useRef, useState } from "react";
import { lessMotion } from "@/lib/spring";

const FRAMES = 10;
const FRAME_MS = 48;
const LOAD_LIMIT_MS = 1500;
const still = (plates: number) => `/week/week-${plates}.jpg`;
const sliding = (plates: number) => [...Array.from({ length: FRAMES }, (_, i) => `/week/week-${plates}-${String(i + 1).padStart(2, "0")}.jpg`), still(plates)];

const waiting = new Map<number, Promise<void>>();
/** Fetch the frames of plate number `plates` sliding on, before they are needed. */
export function loadPlate(plates: number): Promise<void> {
  if (plates < 1 || plates > 7) return Promise.resolve();
  let load = waiting.get(plates);
  if (!load) {
    load = Promise.all(
      sliding(plates).map((src) => {
        const image = new Image();
        image.src = src;
        return image.decode();
      }),
    ).then(() => undefined);
    load.catch(() => waiting.delete(plates)); // the network came back: the next try fetches again
    waiting.set(plates, load);
  }
  return load;
}

/**
 * One plate for every day visited this week. When `slide` changes (a check-in just
 * arrived), the newest plate slides on; on a normal page load it is simply there.
 */
export function WeekBar({ plates, slide }: { plates: number; slide: number }) {
  /** null: the finished picture. -1: still without the new plate, while its frames load. */
  const [frame, setFrame] = useState<number | null>(null);
  const [seen, setSeen] = useState(slide);
  // Changed while rendering, not in an effect, so the finished picture never flashes first.
  if (seen !== slide) {
    setSeen(slide);
    if (plates > 0 && !lessMotion()) setFrame(-1);
  }

  const played = useRef(slide);
  useEffect(() => {
    if (played.current === slide) return;
    played.current = slide;
    if (plates < 1 || lessMotion()) return;
    let live = true;
    let timer: ReturnType<typeof setInterval> | undefined;
    const late = new Promise<never>((_, reject) => setTimeout(() => reject(new Error("late")), LOAD_LIMIT_MS));
    Promise.race([loadPlate(plates), late])
      .then(() => {
        if (!live) return;
        let i = 0;
        setFrame(0);
        timer = setInterval(() => {
          i += 1;
          if (i > FRAMES) {
            clearInterval(timer);
            setFrame(null);
          } else setFrame(i);
        }, FRAME_MS);
      })
      .catch(() => {
        if (live) setFrame(null); // too slow: the plate is just there
      });
    return () => {
      live = false;
      clearInterval(timer);
      setFrame(null);
    };
  }, [slide, plates]);

  const pictures = frame === null ? [still(plates)] : [still(plates - 1), ...sliding(plates)];
  const shown = frame === null ? 0 : frame + 1;
  return (
    <div aria-hidden className="relative aspect-[783/694] w-full overflow-hidden bg-night">
      {pictures.map((src, i) => (
        // eslint-disable-next-line @next/next/no-img-element
        <img key={src} src={src} alt="" width={783} height={694} draggable={false} className="absolute inset-0 h-full w-full object-cover" style={{ opacity: i === shown ? 1 : 0 }} />
      ))}
      <div className="absolute inset-x-0 top-0 h-[17%] bg-gradient-to-b from-night to-night/0" />
      <div className="absolute inset-x-0 bottom-0 h-[38%] bg-gradient-to-b from-night/0 to-night" />
      <div className="absolute inset-y-0 left-0 hidden w-16 bg-gradient-to-r from-night to-night/0 sm:block" />
      <div className="absolute inset-y-0 right-0 hidden w-16 bg-gradient-to-l from-night to-night/0 sm:block" />
    </div>
  );
}
