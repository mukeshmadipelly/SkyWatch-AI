/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        navy: {
          950: "#080e18",
          900: "#101925",
          850: "#14202f",
          800: "#1a293b",
          700: "#26374b",
          600: "#3b5066",
        },
        cyanaccent: "#22d3ee",
      },
      fontFamily: {
        sans: ["Inter Variable", "system-ui", "-apple-system", "sans-serif"],
        mono: ["IBM Plex Mono", "ui-monospace", "SFMono-Regular", "monospace"],
      },
    },
  },
  plugins: [],
};
