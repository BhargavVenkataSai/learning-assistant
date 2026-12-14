import typography from '@tailwindcss/typography'

/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  darkMode: 'class',
  theme: {
    extend: {
      colors: {
        brand: {
          50: '#edf0ff',
          100: '#e2e6ff',
          200: '#d5d8ec',
          300: '#c8caff',
          400: '#a3affc',
          500: '#6468c9',
          600: '#4b4eab',
          700: '#383984',
          800: '#30386d',
          900: '#252950',
          950: '#171933',
        },
        surface: {
          50: '#f8fafc',
          100: '#f1f5f9',
          200: '#e2e8f0',
          300: '#cbd5e1',
          400: '#94a3b8',
          500: '#414f64',
          600: '#354257',
          700: '#283548',
          800: '#1b2432',
          900: '#141a25',
        }
      },
      fontFamily: {
        sans: ['DM Sans', 'system-ui', 'sans-serif'],
      },
    },
  },
  plugins: [typography],
}
