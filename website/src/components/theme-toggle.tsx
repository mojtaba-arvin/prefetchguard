import { Moon, Sun } from 'lucide-react'

import { useTheme } from '@/lib/theme'
import { cn } from '@/lib/utils'

export function ThemeToggle({ className }: { className?: string }) {
  const { theme, toggleTheme } = useTheme()
  const isDark = theme === 'dark'

  return (
    <button
      type="button"
      onClick={toggleTheme}
      aria-label={isDark ? 'Switch to light mode' : 'Switch to dark mode'}
      title={isDark ? 'Light mode' : 'Dark mode'}
      className={cn(
        'relative inline-flex h-9 w-16 items-center rounded-full border bg-card p-1 transition-colors hover:bg-accent focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring',
        className,
      )}
    >
      <span
        aria-hidden
        className={cn(
          'absolute top-1 left-1 grid size-7 place-items-center rounded-full bg-primary text-primary-foreground shadow-sm transition-transform duration-300 motion-reduce:transition-none',
          isDark && 'translate-x-7',
        )}
      >
        {isDark ? <Moon className="size-3.5" /> : <Sun className="size-3.5" />}
      </span>
      <Sun aria-hidden className="ml-1 size-3.5 text-muted-foreground" />
      <Moon aria-hidden className="ml-auto mr-1 size-3.5 text-muted-foreground" />
    </button>
  )
}
