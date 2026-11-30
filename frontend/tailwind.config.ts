import type { Config } from "tailwindcss";

export default {
  content: [
    "./src/pages/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/components/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/app/**/*.{js,ts,jsx,tsx,mdx}",
  ],
  theme: {
    extend: {
      colors: {
        canvas: "#0b1220",
        panel: "#162033",
        elevated: "#121a2b",
        line: "#24314a",
        ink: "#e8eef9",
        mute: "#8b9bb8",
        accent: "#3dd6c6",
        warn: "#f0b429",
        danger: "#f07178",
        ok: "#7fd99a",
      },
      boxShadow: {
        panel: "0 12px 40px rgba(0,0,0,0.35)",
      },
    },
  },
  plugins: [],
} satisfies Config;
