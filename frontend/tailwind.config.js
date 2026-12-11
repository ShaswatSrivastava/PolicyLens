/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      fontFamily: {
        sans: ['"Inter"', '"Noto Sans Devanagari"', "system-ui", "sans-serif"],
      },
      colors: {
        ivory: "#FAF8F5",
        cream: "#F3EFEA",
        warmBorder: "#E5DFD5",
        saffron: {
          DEFAULT: "#E86F1F",
          hover: "#CF5B10",
          soft: "#FFF3EA",
        },
        emeraldCivic: {
          DEFAULT: "#138808",
          teal: "#0F5132",
          soft: "#EAF7EE",
        },
        charcoal: "#1E242B",
        slateInk: "#4A5568",
      },
      boxShadow: {
        soft: "0 1px 3px 0 rgba(30, 36, 43, 0.05), 0 1px 2px -1px rgba(30, 36, 43, 0.04)",
        card: "0 10px 28px -6px rgba(30, 36, 43, 0.08), 0 2px 6px -1px rgba(30, 36, 43, 0.04)",
      },
    },
  },
  plugins: [],
};
