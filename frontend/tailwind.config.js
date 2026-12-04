/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: {
        brand: {
          50: '#f0f6ff',
          100: '#e0edfe',
          600: '#0f4c81',
          700: '#0c3d68',
          800: '#092e4f',
        },
      },
    },
  },
  plugins: [],
}
