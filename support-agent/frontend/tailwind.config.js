/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        brand: {
          DEFAULT: "#2f5a46",
          hover: "#254939",
          soft: "#eef4f0",
        },
      },
    },
  },
  plugins: [],
};
