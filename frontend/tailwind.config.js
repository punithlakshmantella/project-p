/** @type {import('tailwindcss').Config} */
export default {
  darkMode: "class",
  content: ["./index.html", "./src/**/*.{js,jsx}"],
  theme: {
    extend: {
      fontFamily: {
        sans: ['"IBM Plex Sans"', "ui-sans-serif", "system-ui", "sans-serif"],
        mono: ['"IBM Plex Mono"', "ui-monospace", "SFMono-Regular", "monospace"],
      },
      colors: {
        aws: {
          navy: "#232F3E",
          navyDark: "#161E29",
          orange: "#FF9900",
          orangeHover: "#EC7211",
          teal: "#00A1C9",
          indigo: "#4F46E5",
        },
      },
    },
  },
  plugins: [],
};
