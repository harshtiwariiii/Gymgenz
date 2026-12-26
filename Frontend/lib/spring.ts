/**
 * Springs for things that follow a finger. A CSS transition starts from a standstill
 * every time its goal changes; a spring keeps its speed, so a tile, a card or the ruler
 * can change direction half way and still move smoothly.
 *
 * All springs share one animation frame loop, which stops when nothing moves. With
 * "reduce motion" on, a spring jumps straight to its goal.
 */
export type Spring = {
  readonly x: number;
  readonly goal: number;
  /** Move to a goal, keeping the current speed (or starting with `speed`, per second). */
  go: (goal: number, speed?: number) => void;
  /** Be there now, at rest. */
  jump: (x: number) => void;
  stop: () => void;
};

type Body = { x: number; v: number; goal: number; stiffness: number; damping: number; draw: (x: number) => void };

const moving = new Set<Body>();
let frame = 0;
let last = 0;

function tick(now: number) {
  const dt = Math.min(0.032, (now - last) / 1000);
  last = now;
  moving.forEach((b) => {
    // Four small steps a frame keep a stiff spring steady at 60 Hz.
    for (let i = 0; i < 4; i++) {
      b.v += ((b.goal - b.x) * b.stiffness - b.v * b.damping) * (dt / 4);
      b.x += b.v * (dt / 4);
    }
    if (Math.abs(b.v) < 0.002 && Math.abs(b.goal - b.x) < 0.0005) {
      b.x = b.goal;
      b.v = 0;
      moving.delete(b);
    }
    b.draw(b.x);
  });
  frame = moving.size ? requestAnimationFrame(tick) : 0;
}

export const lessMotion = () => window.matchMedia("(prefers-reduced-motion: reduce)").matches;

export function createSpring(start: number, draw: (x: number) => void, stiffness = 340, damping = 26): Spring {
  const body: Body = { x: start, v: 0, goal: start, stiffness, damping, draw };
  const jump = (x: number) => {
    moving.delete(body);
    body.x = body.goal = x;
    body.v = 0;
    draw(x);
  };
  return {
    get x() {
      return body.x;
    },
    get goal() {
      return body.goal;
    },
    go(goal, speed) {
      if (lessMotion()) return jump(goal);
      body.goal = goal;
      if (speed !== undefined) body.v = speed;
      moving.add(body);
      if (!frame) {
        last = performance.now();
        frame = requestAnimationFrame(tick);
      }
    },
    jump,
    stop: () => void moving.delete(body),
  };
}
