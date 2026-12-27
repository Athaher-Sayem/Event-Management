/** @type {import("tailwindcss").Config} */
module.exports = {
  content: ["./templates/**/*.html"],
  theme: {
    extend: {
      colors: { brand: { DEFAULT: "#A31D1D", dark: "#6D2323" }, cream: "#FEF9E1" },
    },
  },
};
