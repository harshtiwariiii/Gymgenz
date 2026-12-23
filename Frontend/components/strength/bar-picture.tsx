"use client";

import { useEffect, useState } from "react";
import { BAR_STEPS, barPicture, barStep } from "@/lib/strength";

/**
 * The 3D bar for barbell exercises (crossfades in 180 ms when the weight changes), or the
 * ember glow for anything else. The box always has the pictures' shape (783 x 482), so
 * nothing below it jumps while a picture loads.
 *
 * Only the picture for the current weight is loaded; once it is in, the two next to it
 * (2.5 kg up and down) are fetched too, so the next tap is instant. Not all 41.
 */
export function BarPicture({ weight, barbell }: { weight: number; barbell: boolean }) {
  const step = barStep(weight);
  const target = barPicture(step);
  // Pictures on screen, bottom to top: the one being replaced stays under the new one
  // until the new one has loaded and faded in.
  const [layers, setLayers] = useState<string[]>([target]);
  const [loaded, setLoaded] = useState<Record<string, boolean>>({});

  useEffect(() => {
    if (barbell) setLayers((current) => (current[current.length - 1] === target ? current : [...current.filter((s) => s !== target), target]));
  }, [barbell, target]);

  useEffect(() => {
    if (!barbell || !loaded[target]) return;
    for (const next of [step - 1, step + 1]) {
      if (next >= 0 && next < BAR_STEPS) new Image().src = barPicture(next);
    }
    const timer = setTimeout(() => setLayers((current) => (current[current.length - 1] === target ? [target] : current)), 220);
    return () => clearTimeout(timer);
  }, [barbell, loaded, step, target]);

  const markLoaded = (src: string) => setLoaded((done) => (done[src] ? done : { ...done, [src]: true }));

  return (
    <div aria-hidden className="relative aspect-[783/482] w-full overflow-hidden bg-night">
      {barbell ? (
        layers.map((src) => (
          // eslint-disable-next-line @next/next/no-img-element
          <img
            key={src}
            src={src}
            alt=""
            draggable={false}
            decoding="async"
            ref={(el) => {
              if (el?.complete && el.naturalWidth > 0) markLoaded(src);
            }}
            onLoad={() => markLoaded(src)}
            className="absolute inset-0 h-full w-full object-cover transition-opacity duration-[180ms] ease-linear motion-reduce:transition-none"
            style={{ opacity: src === target ? (loaded[src] ? 1 : 0) : 1, zIndex: src === target ? 2 : 1 }}
          />
        ))
      ) : (
        <div className="absolute inset-0" style={{ background: "radial-gradient(62% 58% at 50% 82%, rgba(255,74,38,.55), rgba(255,74,38,.16) 55%, rgba(255,74,38,0) 78%)" }} />
      )}
      <div className="pointer-events-none absolute inset-x-0 top-0 z-[3] h-[21%] bg-gradient-to-b from-night to-night/0" />
      <div className="pointer-events-none absolute inset-x-0 bottom-0 z-[3] h-[38%] bg-gradient-to-b from-night/0 to-night" />
    </div>
  );
}
