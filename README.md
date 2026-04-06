# zxtractor

Extract a style guide from any URL and output a self-contained HTML file.

## Installation

```bash
pip install -r requirements.txt
```

## Usage

```bash
# Basic — auto-names the output file
python zxtractor.py https://example.com

# Custom output filename
python zxtractor.py https://example.com --out my-styleguide.html
python zxtractor.py https://example.com -o my-styleguide.html
```

## What it extracts

| Token | Details |
|---|---|
| **Colors** | HEX, RGB, RGBA, HSL from inline + external CSS |
| **Font families** | All font stacks, first-family extracted |
| **Type scale** | All `font-size` values |
| **Font weights** | All `font-weight` values |
| **Line heights** | All `line-height` values |
| **Spacing** | Unique `margin` / `padding` shorthand values |
| **Border radius** | All `border-radius` values |
| **Box shadows** | All `box-shadow` values |
| **Transitions** | All `transition` values |
| **Buttons** | Detected button elements from the page |
| **Navigation** | Links found in `<nav>` |
| **Favicon + meta** | Page title, description, favicon |

## Output

A single self-contained `.html` file with:
- Sidebar navigation
- Color palette swatches
- Typography specimens (H1–H6, body, blockquote)
- Kitchen sink: lists, table, code, images, hr
- Menu patterns: primary, secondary, footer
- Full token lists

## Roadmap

- [ ] `--format tailwind` — export as `tailwind.config.js`
- [ ] `--format css-vars` — export as CSS custom properties
- [ ] `--format json` — export raw design tokens as JSON
- [ ] `--format scss` — export as SCSS variables

## Requirements

- Python 3.8+
- No Node.js required

## License

MIT
