/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: {
        cream: "#FAF6EE",
        parchment: "#F3ECDE",
        card: "#FFFDFA",
        forest: {
          DEFAULT: "#1F4D3A",
          dark: "#16392B",
          soft: "#E6EFEA",
          muted: "#3B6B56",
        },
        terracotta: {
          DEFAULT: "#C85A32",
          dark: "#A64522",
          soft: "#FAECE6",
        },
        turmeric: {
          DEFAULT: "#C98D20",
          soft: "#FCF3DF",
        },
        ink: {
          DEFAULT: "#1F2421",
          muted: "#5A605B",
          subtle: "#80857F",
        },
        line: "#E4DCCD",
      },
      fontFamily: {
        display: ['"Fraunces"', "Georgia", "serif"],
        sans: ['"Plus Jakarta Sans"', "system-ui", "sans-serif"],
      },
      boxShadow: {
        warm: "0 8px 30px -12px rgba(31, 36, 33, 0.12)",
        soft: "0 2px 12px -4px rgba(31, 36, 33, 0.08)",
      },
    },
  },
  plugins: [],
};
