import type { Config } from "tailwindcss";

/**
 * GymFlow's dark theme. Near-black canvas, cards one step lighter, one volt-lime
 * accent for actions and highlights. Text on the accent is always near-black.
 * Contrast on the canvas: ink 18:1, muted 7.9:1, brand 15:1; small grey text is zinc-400
 * (7.8:1). WCAG AA needs 4.5:1.
 *
 * "Night gym" (Log workout and the member home screen, for now): night background, smoke
 * cards, key buttons, dark red main buttons with white text (7.7:1), ember for the
 * headline's second line, graphs and the rest timer, ember text for "Now" on smoke, the
 * record yellow for the record stamp and plan warnings, soft secondary text.
 */
const config: Config = {
  content: ["./app/**/*.{ts,tsx}", "./components/**/*.{ts,tsx}", "./lib/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        canvas: "#060708",
        surface: "#060708",
        panel: "#0e1013",
        raised: "#16191e",
        border: "#252a31",
        ink: "#f3f4f6",
        muted: "#9ca3af",
        brand: { DEFAULT: "#c4f04d", hover: "#d6f87f", ink: "#0b0d06" },
        accent: "#34d399",
        night: "#07070A",
        smoke: "#18181C",
        key: "#26262C",
        main: { DEFAULT: "#B00000", ink: "#FFFFFF" },
        ember: { DEFAULT: "#FF4A26", ink: "#0B0B0E", text: "#FF7A5E" },
        record: "#FFC21A",
        soft: "#C3C6CE"
      },
      fontFamily: {
        sans: ["ui-sans-serif", "system-ui", "-apple-system", "Segoe UI", "Roboto", "Noto Sans", "Noto Sans Devanagari", "Helvetica Neue", "Arial", "sans-serif"]
      },
      boxShadow: {
        soft: "0 1px 0 rgba(255,255,255,0.04) inset, 0 12px 32px rgba(0,0,0,0.45)",
        glow: "0 0 0 1px rgba(196,240,77,0.35), 0 8px 30px rgba(196,240,77,0.18)"
      },
      keyframes: {
        "fade-up": { "0%": { opacity: "0", transform: "translateY(8px)" }, "100%": { opacity: "1", transform: "translateY(0)" } },
        stamp: { "0%": { transform: "scale(1.25) rotate(-6deg)", opacity: "0" }, "60%": { transform: "scale(.97) rotate(-3deg)", opacity: "1" }, "100%": { transform: "rotate(-3deg)" } },
        draw: { "0%": { clipPath: "inset(0 100% 0 0)" }, "100%": { clipPath: "inset(0)" } },
        "sheet-up": { "0%": { transform: "translateY(10px)", opacity: "0" }, "100%": { transform: "none", opacity: "1" } }
      },
      animation: {
        "fade-up": "fade-up 0.5s ease-out both",
        stamp: "stamp 350ms cubic-bezier(.2,.8,.2,1) backwards",
        draw: "draw 1.1s cubic-bezier(.3,0,.1,1) .2s backwards",
        "sheet-up": "sheet-up 250ms cubic-bezier(.2,.8,.2,1)"
      }
    }
  },
  plugins: []
};

export default config;
