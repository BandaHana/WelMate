# Design: WelMate 财伴

The locked system. Every Hallmark run reads this first and pages share it. Change it on purpose; the file is the rule.

## System
- Genre: modern-minimal
- Shape of the first page: app screen
- Theme: custom (vibe: "airy Apple light clarity with three-tier surface depth")
- Axes: light/grotesk-sans/cool · posture: restrained

## Tokens
`frontend/tokens.css` is the source of truth. The roles:
```css
:root {
  --color-paper: oklch(96.8% 0.003 260);  --color-paper-2: oklch(94.2% 0.005 260);  --color-paper-3: oklch(91.0% 0.007 260);
  --color-surface: oklch(99.5% 0.002 260);  --color-surface-subtle: oklch(98.2% 0.003 260);
  --color-ink: oklch(19.5% 0.010 260);  --color-ink-2: oklch(34.0% 0.010 260);  --color-muted: oklch(52.0% 0.010 260);
  --color-rule: oklch(90.5% 0.006 260);  --color-rule-2: oklch(83.0% 0.008 260);  --color-field-edge: oklch(64% 0.008 260);
  --color-accent: oklch(50.5% 0.175 254);  --color-accent-ink: oklch(99.0% 0.003 260);  --color-focus: oklch(56.0% 0.185 254);
  --font-display: system-ui, -apple-system, BlinkMacSystemFont, "PingFang SC", "Hiragino Sans GB", "Segoe UI", "Microsoft YaHei", "Noto Sans CJK SC", sans-serif;
  --font-body: var(--font-display);  --font-outlier: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
  --radius-card: 18px;  --radius-stock: 12px;  --radius-input: 10px;  --radius-pill: 999px;  --rule-hair: 1px;
  --shadow-sheet: 0 1px 2px oklch(20% 0.01 260 / 0.03), 0 8px 24px -10px oklch(20% 0.01 260 / 0.07);
}
```
The spacing scale, the 1.2 app type scale, the soft Apple depth shadows, the easings and the durations live in `frontend/tokens.css`.

## Controls
- Primary: Apple sapphire blue capsule (`--color-accent` fill, `--color-accent-ink` text) · `999px` (`--radius-pill`) · `40px` (`44px` hit target)
- Secondary: crisp white capsule (`--color-surface` fill, `--color-ink` text, `1px` `--color-rule-2` edge) · same radius and height
- Tertiary: Apple blue text links (`--color-accent`) with `--color-accent-tint` hover wash
- Fields: `--color-surface` fill, `1px` `--color-field-edge` edge (3:1 on surface), `--radius-input`, focus via `--color-accent` edge + `--shadow-focus-ring`
- Focus: instant soft rounded halo (`--shadow-focus-ring`, or `--shadow-focus-ring-inset` for clipped tabs/menu options) with `outline: 2px solid transparent` for forced-colors access

## Motion
- Character: calm state-only transitions (`--dur-micro` on `--ease-out`, zero bounce, zero multi-signal lift); under `prefers-reduced-motion: reduce` everything ends at once.

## Exports
`frontend/tokens.css` and `.streamlit/config.toml` in this project.
