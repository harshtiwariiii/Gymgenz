import type { Config } from "tailwindcss";

/**
 * GymFlow's dark theme. Near-black canvas, cards one step lighter, one volt-lime
 * accent for actions and highlights. Text on the accent is always near-black.
 * Contrast on the canvas: ink 18:1, muted 7.9:1, brand 15:1; small grey text is zinc-400
 * (7.8:1). WCAG AA needs 4.5:1.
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
        accent: "#34d399"
      },
      fontFamily: {
        sans: ["ui-sans-serif", "system-ui", "-apple-system", "Segoe UI", "Roboto", "Noto Sans", "Noto Sans Devanagari", "Helvetica Neue", "Arial", "sans-serif"]
      },
      boxShadow: {
        soft: "0 1px 0 rgba(255,255,255,0.04) inset, 0 12px 32px rgba(0,0,0,0.45)",
        glow: "0 0 0 1px rgba(196,240,77,0.35), 0 8px 30px rgba(196,240,77,0.18)"
      },
      keyframes: {
        "fade-up": { "0%": { opacity: "0", transform: "translateY(8px)" }, "100%": { opacity: "1", transform: "translateY(0)" } }
      },
      animation: {
        "fade-up": "fade-up 0.5s ease-out both"
      }
    }
  },
  plugins: []
};

export default config;
