# ClariX — Brand Identity & Design System

## 1. Brand Mark Explanation — Asymmetrical Dual-Path Convergence X
The custom ClariX symbol (`frontend/src/components/brand/ClariXLogo.jsx`) is constructed from two independent geometric vector paths:
- **Left path (Client Intent):** Anchored slightly firmer on the left edge, representing the client's confirmed instruction.
- **Right path (Company Action):** Entering symmetrically opposite in accent blue, representing the company's proposed action.
- **Central negative-space aperture:** The two paths stop intentionally short of overlapping, forming a crisp negative-space diamond at the center that represents the verified point of alignment before execution.

Assets included:
- `ClariXSymbol` — Standalone mark (variants: `auto`, `light`, `dark`, `mono`, `color`)
- `ClariXWordmark` — Exact capitalization `ClariX`
- `ClariXLogo` — Horizontal & compact sidebar lockups
- `ClariXBrandLoader` — Converging-path geometric loading state
- `frontend/public/favicon.svg` & `frontend/public/clarix-icon.svg`

*(No claim of global trademark uniqueness is made without independent legal verification.)*

## 2. Semantic Color Tokens

### Light Theme (Default)
| Token | Value | Purpose |
|---|---|---|
| `--bg-app` | `#F7F8FA` | Main canvas background |
| `--bg-surface` | `#FFFFFF` | Primary cards, sidebar, tables |
| `--text-primary` | `#171A21` | Headings and primary content |
| `--text-secondary` | `#596273` | Supporting copy |
| `--text-muted` | `#687386` | Labels and metadata |
| `--border-default` | `#E1E5EB` | Hairline borders |
| `--accent` | `#3454D1` | Primary action & active states |
| `--brand-navy` | `#14213B` | Brand mark anchor |

### Dark Theme
| Token | Value | Purpose |
|---|---|---|
| `--bg-app` | `#101216` | Main canvas background |
| `--bg-surface` | `#171A20` | Primary surfaces |
| `--bg-subtle` | `#1E222A` | Elevated/inset panels |
| `--text-primary` | `#F1F3F5` | Primary copy |
| `--text-secondary` | `#A6AFBD` | Secondary copy |
| `--border-default` | `#2C323D` | Borders |
| `--accent` | `#91A7FF` | Primary accent |

### Semantic Statuses
- **Approved**: Green (`#15803D` light / `#4ADE80` dark) — *strictly distinct from Verified Outcome*
- **Blocked**: Restrained Red (`#B91C1C` light / `#F87171` dark)
- **Review required**: Amber (`#B45309` light / `#FBBF24` dark)
- **Clarification**: Blue (`#1D4ED8` light / `#60A5FA` dark)
- **Pending / Superseded**: Neutral Grey

## 3. Typography & Spacing
- **UI Typeface:** `Inter`
- **Technical Metadata:** `IBM Plex Mono` (Case IDs, Decision IDs, Receipt IDs, services, builds, timestamps)
- **Scale:** 4px/8px grid, 6–8px corner radii, thin borders, sparing shadows.
