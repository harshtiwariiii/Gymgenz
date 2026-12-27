"use client";

import { useEffect, useRef } from "react";
import { createSpring, type Spring } from "@/lib/spring";

type Tile = { el: HTMLElement; box: DOMRect; size: Spring; x: Spring; y: Spring };
const within = (v: number, r: number) => Math.min(r, Math.max(-r, v));

/**
 * The tile under the finger swells and leans towards it, and the others make room. The
 * finger can slide from one tile to the next. Scrolling the page still works: the browser
 * takes the touch over and every tile springs back. Children marked data-tile take part.
 */
export function TouchTiles({ className, children }: { className?: string; children: React.ReactNode }) {
  const root = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const box = root.current;
    if (!box) return;
    const known = new Map<HTMLElement, Tile>();
    let tiles: Tile[] = [];
    let finger: number | null = null;

    const tileFor = (el: HTMLElement): Tile => {
      const old = known.get(el);
      if (old) return old;
      const draw = () => {
        if (!tile.size || !tile.x || !tile.y) return;
        const rest = tile.size.x === 1 && tile.x.x === 0 && tile.y.x === 0;
        el.style.transform = rest ? "" : `translate(${tile.x.x}px, ${tile.y.x}px) scale(${tile.size.x})`;
        el.style.zIndex = tile.size.x > 1.005 ? "2" : "";
      };
      const tile = { el, box: el.getBoundingClientRect() } as Tile;
      tile.size = createSpring(1, draw);
      tile.x = createSpring(0, draw);
      tile.y = createSpring(0, draw);
      known.set(el, tile);
      return tile;
    };
    const feel = (px: number, py: number) => {
      for (const t of tiles) {
        const { left, top, width, height } = t.box;
        const on = px >= left && px <= left + width && py >= top && py <= top + height;
        t.size.go(on ? 1.06 : 0.965);
        t.x.go(on ? within((px - left) / width - 0.5, 0.5) * 8 : 0);
        t.y.go(on ? within((py - top) / height - 0.5, 0.5) * 6 : 0);
      }
    };
    const down = (e: PointerEvent) => {
      if (finger !== null || e.button > 0) return;
      finger = e.pointerId;
      tiles = Array.from(box.querySelectorAll<HTMLElement>("[data-tile]"), tileFor);
      for (const t of tiles) t.box = t.el.getBoundingClientRect();
      feel(e.clientX, e.clientY);
    };
    const move = (e: PointerEvent) => {
      if (e.pointerId === finger) feel(e.clientX, e.clientY);
    };
    const up = (e: PointerEvent) => {
      if (e.pointerId !== finger) return;
      finger = null;
      for (const t of tiles) {
        t.size.go(1);
        t.x.go(0);
        t.y.go(0);
      }
    };
    box.addEventListener("pointerdown", down);
    window.addEventListener("pointermove", move);
    window.addEventListener("pointerup", up);
    window.addEventListener("pointercancel", up);
    return () => {
      box.removeEventListener("pointerdown", down);
      window.removeEventListener("pointermove", move);
      window.removeEventListener("pointerup", up);
      window.removeEventListener("pointercancel", up);
      known.forEach((t) => {
        t.size.stop();
        t.x.stop();
        t.y.stop();
      });
    };
  }, []);

  return (
    <div ref={root} className={className} style={{ touchAction: "pan-y" }} onDragStart={(e) => e.preventDefault()}>
      {children}
    </div>
  );
}
