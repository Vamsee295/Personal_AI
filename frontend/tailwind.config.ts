import type { Config } from "tailwindcss";

// Colors are CSS variables (src/styles.css) so light/dark swap without dark: classes.
const v = (name: string) => `var(--${name})`;

export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        bg: v("bg"), surface: v("surface"), card: v("card"), ink: v("ink"), "on-ink": v("on-ink"),
        body: v("body"), mute: v("mute"), line: v("line"), "line-strong": v("line-strong"), hover: v("hover"),
        ok: v("ok"), warn: v("warn"), bad: v("bad"),
      },
      fontFamily: {
        sans: ["Inter", "system-ui", "sans-serif"],
        mono: ['"JetBrains Mono"', "monospace"],
      },
    },
  },
  plugins: [],
} satisfies Config;
