import type { Config } from "tailwindcss";

/**
 * GymFlow's look, "Night gym": night background, smoke cards, key-grey controls, and one
 * dark red for the main button (white text, 7.7:1). Ember is for headlines, graphs and
 * highlights; ember.text is the readable step of it for small text (6.6:1 on smoke).
 * Green only ever means "fine", record yellow means "look at this", and red text means
 * something is wrong. Secondary text is soft or muted; WCAG AA needs 4.5:1.
 *
 * Don't give a shadow and a colour the same name: `shadow-x` would then also set the
 * shadow's colour, which once put a white glow around every card.
 */
const config: Config = {
  content: ["./app/**/*.{ts,tsx}", "./components/**/*.{ts,tsx}", "./lib/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        canvas: "#07070A",
        surface: "#07070A",
        panel: "#18181C",
        raised: "#26262C",
        border: "#2F2F36",
        ink: "#FFFFFF",
        muted: "#ABAEB8",
        brand: { DEFAULT: "#B00000", hover: "#C81010", ink: "#FFFFFF" },
        good: { DEFAULT: "#2BC573", ink: "#07070A" },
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
        lift: "0 12px 32px rgba(0,0,0,0.5)"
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
