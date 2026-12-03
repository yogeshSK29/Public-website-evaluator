/** @type {import('tailwindcss').Config} */
import defaultTheme from 'tailwindcss/defaultTheme';

export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      fontFamily: {
        sans: ['Inter', ...defaultTheme.fontFamily.sans],
        mono: ['"JetBrains Mono"', ...defaultTheme.fontFamily.mono],
      },
      colors: {
        // Surfaces
        canvas: '#F7F6F2',   // Primary background: Warm Ivory
        sand: '#EEEDE7',     // Secondary background: Soft Neutral
        paper: '#FFFFFF',    // Soft White surfaces
        line: {
          DEFAULT: '#DEDCD3', // Borders: Warm Grey
          soft: '#E9E7E0',
        },
        // Text
        ink: {
          DEFAULT: '#252923',  // Primary text: Charcoal
          soft: '#3E423B',
          muted: '#777B73',    // Secondary text: Muted Grey
          faint: '#9A9D95',
        },
        // Accents
        forest: {
          50: '#EDF2EE',
          100: '#DAE5DD',
          200: '#B5CABB',
          500: '#527A60',      // Supporting green: Soft Green
          DEFAULT: '#244C3A',  // Primary accent: Deep Forest Green
          700: '#1B3A2C',
          800: '#142C21',
          900: '#0E1F17',
        },
        sage: {
          100: '#E4E9E3',
          DEFAULT: '#829681',  // Secondary accent: Muted Sage
          600: '#6A7D69',
        },
        bronze: {
          50: '#F6F1E7',
          100: '#ECE2CF',
          DEFAULT: '#B49A6C',  // Highlight accent: Champagne Bronze
          700: '#7E6943',
        },
        // Severity scale exactly from specification:
        // Critical: Muted Red #B85C50
        // Serious: Muted Amber #C58B3C
        // Moderate: Soft Gold #D5AD65
        // Minor: Neutral Grey #92978D
        critical: { bg: '#F9ECE9', line: '#EBC3BD', DEFAULT: '#B85C50', text: '#8E382D' },
        serious: { bg: '#FAF2E6', line: '#EED6B2', DEFAULT: '#C58B3C', text: '#8B5B19' },
        moderate: { bg: '#FAF5EA', line: '#F0E2C2', DEFAULT: '#D5AD65', text: '#87692B' },
        minor: { bg: '#F2F3F0', line: '#DCDED9', DEFAULT: '#92978D', text: '#555A51' },
        passed: { bg: '#EDF3EE', line: '#C7DCCE', DEFAULT: '#527A60', text: '#244C3A' },
      },
      fontSize: {
        '2xs': ['0.6875rem', { lineHeight: '1rem' }],
      },
      boxShadow: {
        xs: '0 1px 2px 0 rgba(37, 41, 35, 0.04)',
        card: '0 1px 2px 0 rgba(37, 41, 35, 0.04), 0 1px 3px 0 rgba(37, 41, 35, 0.03)',
        overlay: '0 12px 32px -8px rgba(37, 41, 35, 0.22), 0 2px 6px rgba(37, 41, 35, 0.08)',
      },
      borderRadius: {
        DEFAULT: '0.25rem',
        md: '0.375rem',
        lg: '0.5rem',
      },
      keyframes: {
        fadeIn: {
          from: { opacity: '0' },
          to: { opacity: '1' },
        },
        riseIn: {
          from: { opacity: '0', transform: 'translateY(4px)' },
          to: { opacity: '1', transform: 'translateY(0)' },
        },
        indeterminate: {
          '0%': { transform: 'translateX(-100%)' },
          '100%': { transform: 'translateX(250%)' },
        },
      },
      animation: {
        fadeIn: 'fadeIn 160ms ease-out',
        riseIn: 'riseIn 180ms ease-out',
        indeterminate: 'indeterminate 1.6s ease-in-out infinite',
      },
    },
  },
  plugins: [],
}
