/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: {
        obsidian: {
          bg: "#050505",
          panel: "#090909",
          card: "#111111",
          elevated: "#161616",
          border: "#262626",
          separator: "#1D1D1D",
          track: "#292929",
          fill: "#E5E5E5",
        },
      },
      fontFamily: {
        sans: ["Inter", "system-ui", "-apple-system", "BlinkMacSystemFont", "Segoe UI", "sans-serif"],
      },
    },
  },
  plugins: [],
};
