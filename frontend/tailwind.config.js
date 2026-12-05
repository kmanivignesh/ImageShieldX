/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        background: '#F7F6F0',
        surface: {
          DEFAULT: '#FFFFFF',
          sage: '#E9F0E6',
          coral: '#F9EAE5',
          error: '#FBE8E6',
        },
        brand: {
          green: '#526B55',
          forest: '#24382D',
          teal: '#477C78',
          coral: '#D97D68',
          amber: '#F2D6A1',
        },
        text: {
          primary: '#26332C',
          secondary: '#758078',
          forest: '#24382D',
        },
        border: {
          DEFAULT: '#E4E7DF',
        }
      },
      fontFamily: {
        sans: ['Inter', 'system-ui', 'sans-serif'],
        display: ['"DM Sans"', 'system-ui', 'sans-serif'],
      }
    },
  },
  plugins: [],
}
