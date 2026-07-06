/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,jsx}"],
  theme: {
    extend: {
      fontFamily: {
        // iOS system font stack (SF Pro on Apple devices)
        sans: ["-apple-system", "BlinkMacSystemFont", "SF Pro Text", "Segoe UI", "Roboto", "Helvetica Neue", "sans-serif"],
      },
      colors: {
        ios: {
          blue: "#007AFF",
          bluebg: "#E9F2FF",
          green: "#34C759",
          red: "#FF3B30",
          orange: "#FF9500",
          gray: "#8E8E93",
          bg: "#F2F2F7",
        },
      },
    },
  },
  plugins: [],
};
