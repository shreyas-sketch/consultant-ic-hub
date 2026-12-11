/** Tokens from "Design System from Akshat Dani" (colours, fonts, radius, motion).
 * Colours are CSS variables (see src/shared/styles/index.css), so the app can be light ("day", the default)
 * or dark ("night") without touching a screen. The names are kept from the dark-only first version:
 * "ivory" is the text colour, "panel" a surface, "bg" the page, "hairline" a border. */
const v = (name) => `rgb(var(--c-${name}) / <alpha-value>)`;

export default {
  content: ["./index.html", "./client.html", "./src/**/*.{js,jsx}"],
  theme: {
    extend: {
      colors: {
        bg: v("bg"),
        panel: { DEFAULT: v("panel"), raised: v("panel-raised"), hover: v("hover") },
        hairline: v("hairline"),
        ivory: { DEFAULT: v("ivory"), 70: "rgb(var(--c-ivory) / var(--a-70))", 35: "rgb(var(--c-ivory) / var(--a-35))" },
        gold: { DEFAULT: v("gold"), light: v("gold-light"), deep: v("gold-deep") },
        teal: { DEFAULT: v("teal"), ink: v("teal-ink") },
        rose: v("rose"),
        alert: v("alert"),
        paper: "#FAF8F3",
        ink: v("on-fill"),
        night: { DEFAULT: "#0E1118", 2: "#151a24", line: "#262d3b" },
      },
      fontFamily: {
        sans: ["DM Sans Variable", "system-ui", "sans-serif"],
        display: ["Bricolage Grotesque Variable", "system-ui", "sans-serif"],
        mono: ["JetBrains Mono", "ui-monospace", "monospace"],
      },
      borderRadius: { card: "14px", frame: "18px", input: "10px" },
      letterSpacing: { kicker: "0.12em", wordmark: "0.22em" },
      transitionTimingFunction: { enter: "cubic-bezier(0.2,0.8,0.2,1)", state: "cubic-bezier(0.4,0,0.2,1)" },
      boxShadow: {
        float: "0 24px 60px -12px rgb(var(--c-shadow) / 0.28), 0 2px 6px rgb(var(--c-shadow) / 0.08)",
        card: "0 1px 0 rgb(var(--c-shadow) / 0.04)",
        gold: "0 0 0 3px rgb(var(--c-gold) / 0.18)",
        teal: "0 0 0 1px rgb(var(--c-teal) / 0.12)",
      },
    },
  },
  plugins: [],
};
