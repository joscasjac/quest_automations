// QuestFlows Tailwind preset for the frappe-ui apps: Tailwind's raw palette
// reads the shared tokens, so `bg-gray-100`, `text-gray-900`, `text-blue-600`
// paint in QuestFlows stone and orange instead of frappe-ui's grey and blue.
// SOURCE OF TRUTH: questflows-ui/questflows/tailwind-preset.cjs (synced copy
// in each app). Use after the frappe-ui preset:
//   presets: [require('frappe-ui/tailwind'), require('./src/questflows/tailwind-preset.cjs')]
// The values are CSS variables, so opacity modifiers (`bg-gray-100/50`) do not
// apply to these two scales; pick a lighter step instead.
const stone = {
  50: 'var(--panel-2)',
  100: 'var(--panel-3)',
  200: 'var(--border)',
  300: 'var(--border-2)',
  400: 'var(--qf-stone-400)',
  500: 'var(--qf-stone-500)',
  600: 'var(--muted)',
  700: 'var(--ink-2)',
  800: 'var(--qf-stone-800)',
  900: 'var(--ink)',
}
// One Voice: any "blue" in the UI is the accent
const accent = {
  50: 'color-mix(in srgb, var(--blue) 5%, var(--panel))',
  100: 'color-mix(in srgb, var(--blue) 10%, var(--panel))',
  200: 'color-mix(in srgb, var(--blue) 20%, var(--panel))',
  300: 'var(--blue-300)',
  400: 'var(--accent-mark)',
  500: 'var(--accent-mark)',
  600: 'var(--blue)',
  700: 'var(--blue-600)',
  800: 'var(--blue-deep)',
  900: 'var(--blue-deep)',
}
const state = (ink, dot, bg) => ({ 50: bg, 100: bg, 200: `color-mix(in srgb, ${dot} 25%, var(--panel))`, 300: `color-mix(in srgb, ${dot} 45%, var(--panel))`, 400: dot, 500: dot, 600: dot, 700: ink, 800: ink, 900: ink })

module.exports = {
  theme: {
    extend: {
      colors: {
        gray: stone,
        blue: accent,
        amber: state('var(--warning-ink)', 'var(--warning)', 'var(--warning-bg)'),
        green: state('var(--success-ink)', 'var(--success)', 'var(--success-bg)'),
        red: state('var(--danger-ink)', 'var(--danger)', 'var(--danger-bg)'),
      },
      fontFamily: {
        sans: ['Geist', 'system-ui', '-apple-system', 'Segoe UI', 'Arial', 'sans-serif'],
      },
      // 16px panels, 10px fields and rows, 8px small things; actions are pills (rounded-full)
      borderRadius: {
        sm: '8px',
        DEFAULT: '10px',
        md: '10px',
        lg: '12px',
        xl: '16px',
        '2xl': '20px',
      },
      // Geist at its natural tracking, tighter as it grows
      fontSize: {
        '2xs': ['11px', { lineHeight: '1.15', letterSpacing: '0', fontWeight: '400' }],
        xs: ['12px', { lineHeight: '1.15', letterSpacing: '0', fontWeight: '400' }],
        sm: ['13px', { lineHeight: '1.15', letterSpacing: '0', fontWeight: '400' }],
        base: ['14px', { lineHeight: '1.15', letterSpacing: '0', fontWeight: '400' }],
        lg: ['16px', { lineHeight: '1.25', letterSpacing: '-0.02em', fontWeight: '400' }],
        xl: ['18px', { lineHeight: '1.3', letterSpacing: '-0.025em', fontWeight: '400' }],
        '2xl': ['20px', { lineHeight: '1.25', letterSpacing: '-0.03em', fontWeight: '400' }],
        'p-xs': ['12px', { lineHeight: '1.5', letterSpacing: '0', fontWeight: '400' }],
        'p-sm': ['13px', { lineHeight: '1.5', letterSpacing: '0', fontWeight: '400' }],
        'p-base': ['14px', { lineHeight: '1.5', letterSpacing: '0', fontWeight: '400' }],
        '3xl': ['26px', { lineHeight: '32px', letterSpacing: '-0.035em', fontWeight: '400' }],
      },
      // flat: panels never lift; only floating layers (menus, dialogs) shadow
      boxShadow: {
        sm: 'none',
        DEFAULT: 'none',
        md: 'var(--shadow-md)',
        lg: 'var(--shadow-md)',
        xl: 'var(--shadow-md)',
        '2xl': 'var(--shadow-md)',
      },
    },
  },
}
