import type { Config } from "tailwindcss";
import forms from "@tailwindcss/forms";

const config: Config = {
  content: ["./app/**/*.{ts,tsx}", "./components/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        ink: "#17202A",
        paper: "#F7F7F2",
        line: "#D8D7CD",
        accent: "#0E7C86",
        coral: "#C8553D",
        olive: "#6B7D3A",
      },
    },
  },
  plugins: [forms],
};

export default config;

