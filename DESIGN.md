---
version: alpha
name: Vision Smart Energy — Soft Roast
description: A warm, tactile neumorphic control surface for occupancy and energy intelligence.
colors:
  primary: "#06331F"
  primary-deep: "#042315"
  primary-soft: "#0E5A3C"
  on-primary: "#F4F7F3"
  secondary: "#C6966C"
  tertiary: "#B88C64"
  mocha: "#857964"
  canvas: "#F0F0F3"
  surface: "#F5F5F8"
  surface-raised: "#FAFAFC"
  highlight: "#FFFFFF"
  shadow: "#DDDDE4"
  muted: "#BABBC7"
  ink: "#1E2320"
  ink-soft: "#5C625E"
  danger: "#E04B45"
  gold: "#F2C94C"
  dark:
    surface: "#0C1712"
    surface-raised: "#132219"
    on-surface: "#E7EDE8"
    shadow: "#06100B"
    highlight: "#1C3327"
    primary: "#7DE0BB"
    on-primary: "#04110C"
typography:
  display:
    fontFamily: "Sora, Manrope, sans-serif"
    fontSize: 40px
    fontWeight: 700
    lineHeight: 1.05
    letterSpacing: -0.03em
  headline:
    fontFamily: "Sora, Manrope, sans-serif"
    fontSize: 28px
    fontWeight: 600
    lineHeight: 1.15
    letterSpacing: -0.02em
  title:
    fontFamily: "Sora, Manrope, sans-serif"
    fontSize: 20px
    fontWeight: 600
    lineHeight: 1.3
    letterSpacing: -0.01em
  body:
    fontFamily: "Manrope, sans-serif"
    fontSize: 15px
    fontWeight: 400
    lineHeight: 1.6
    letterSpacing: 0em
  label:
    fontFamily: "Manrope, sans-serif"
    fontSize: 12px
    fontWeight: 600
    lineHeight: 1.2
    letterSpacing: 0.08em
  data:
    fontFamily: "Manrope, sans-serif"
    fontSize: 13px
    fontWeight: 600
    lineHeight: 1.2
    letterSpacing: 0.01em
    fontFeature: "tnum"
rounded:
  sm: 10px
  md: 16px
  lg: 24px
  xl: 28px
  full: 9999px
spacing:
  xs: 4px
  sm: 8px
  md: 12px
  lg: 16px
  xl: 24px
  xxl: 32px
  xxxl: 48px
  gutter: 24px
  margin: 32px
motion:
  state-change:
    duration: 120ms
    delay: 0ms
    timingFunction: ease-out
  hover:
    duration: 160ms
    delay: 0ms
    timingFunction: ease-out
  surface-enter:
    duration: 260ms
    delay: 0ms
    timingFunction: cubic-bezier(0.22, 1, 0.36, 1)
  surface-exit:
    duration: 160ms
    delay: 0ms
    timingFunction: cubic-bezier(0.4, 0, 1, 1)
components:
  button-primary:
    backgroundColor: "{colors.primary}"
    textColor: "{colors.on-primary}"
    rounded: "{rounded.full}"
    padding: "12px 24px"
    height: 48px
  button-primary-hover:
    backgroundColor: "{colors.primary-soft}"
    textColor: "{colors.on-primary}"
    rounded: "{rounded.full}"
  button-primary-pressed:
    backgroundColor: "{colors.primary-deep}"
    textColor: "{colors.on-primary}"
    rounded: "{rounded.full}"
  button-secondary:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.primary}"
    rounded: "{rounded.full}"
    padding: "12px 24px"
    height: 48px
  button-icon:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.primary}"
    rounded: "{rounded.full}"
    size: 48px
    height: 48px
    width: 48px
  chip-selected:
    backgroundColor: "{colors.surface-raised}"
    textColor: "{colors.primary}"
    rounded: "{rounded.full}"
    padding: "8px 16px"
  card:
    backgroundColor: "{colors.canvas}"
    textColor: "{colors.ink}"
    rounded: "{rounded.lg}"
    padding: 24px
  input:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.ink}"
    rounded: "{rounded.md}"
    padding: "12px 16px"
    height: 48px
  nav-active:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.primary}"
    rounded: "{rounded.full}"
    padding: "8px 18px"
  presence-dial:
    backgroundColor: "{colors.canvas}"
    textColor: "{colors.primary}"
    rounded: "{rounded.full}"
    size: 220px
---

# Design System: Vision Smart Energy — Soft Roast

## Overview

**Creative North Star: "The Quiet Roastery"**

The interface should feel like a warm café counter just after opening: matte, softly pressed surfaces that catch a low morning light, deep forest green used like a cup sleeve rather than a billboard, and latte tones that make numbers feel edible. This is neumorphism used as a control surface, not as decoration. Every panel is the same pale clay as the page and is separated from its neighbour by light and shadow alone — no borders, no glass, no dark chrome.

The system is calm but not sleepy. This is a live operations console, so the softness lives in the *material* while the *information* stays crisp: tabular numbers, clear occupancy states, and a single green signal that means "working". Ornament is almost absent. Depth does the work that outlines and gradients used to do, which is why the rules around light direction and elevation are stricter here than in a typical UI.

The source palette is the Starbucks neumorphism concept's own six colours — forest `#06331F`, caramel `#C6966C`, latte `#B88C64`, mocha `#857964`, cool grey `#BABBC7` and shadow `#DDDDE4` — lifted onto a slightly brighter canvas so a dense dashboard remains legible. The brand language is adapted, not copied: no Starbucks marks, no coffee photography, no loyalty metaphors.

**Key Characteristics:**
- Monochrome pale-clay surfaces; depth comes only from paired light/shadow.
- Deep forest green as the single interactive accent, kept under ~10% of any screen.
- Latte, caramel and mocha carry secondary data and warmth; never used for actions.
- Fully rounded pills and circular icon buttons; cards use soft 24px squircles.
- One fixed light source: top-left. Every shadow obeys it.
- Numbers are the hero: tabular, high-contrast, and larger than their labels.

## Colors

A warm, low-saturation palette: pale clay, deep green, and coffee. It reads soft at a glance and stays legible at dashboard density.

### Primary
- **Forest Sleeve** (`#06331F`): The single action colour. Primary buttons, the active nav pill, the presence-dial arc, focus rings, and the "on" state of a device. Its darkness gives the soft page its only strong anchor.
- **Forest Deep** (`#042315`): Pressed and disabled-strong states only; never a background for long text.
- **Forest Soft** (`#0E5A3C`): Hover state for primary actions and the fill of small positive badges.
- **On-Forest** (`#F4F7F3`): Text and icons placed on forest green.

### Secondary
- **Steamed Caramel** (`#C6966C`): Warm emphasis for secondary metrics — energy saved, CO₂e avoided, cost projections. Always paired with an icon or label; never the only signal.

### Tertiary
- **Latte** (`#B88C64`) and **Roast Mocha** (`#857964`): Tertiary series in charts, timestamps, and quiet metadata. Mocha is the preferred colour for secondary body text on clay.

### Neutral
- **Pale Clay** (`#F0F0F3`): The page canvas and the face of every card. Neumorphism requires surface and background to be the same colour; do not "help" it with white cards.
- **Clay Lift** (`#F5F5F8`) and **Clay High** (`#FAFAFC`): Slightly lifted fills for inset controls, segmented tracks, and selected chips.
- **Pure Light** (`#FFFFFF`): The highlight side of every raised shadow. Also the only white in the system.
- **Cool Shadow** (`#DDDDE4`): The shade side of every raised and inset shadow. Never used as a text or border colour.
- **Muted Stone** (`#BABBC7`): Disabled labels, dividers and inactive icons.
- **Ink** (`#1E2320`): Primary text. A near-black green, never pure black.
- **Soft Ink** (`#5C625E`): Secondary text and captions.
- **Signal Red** (`#E04B45`): "Hot"/critical/offline. The only saturated red; used sparingly.
- **Siren Gold** (`#F2C94C`): Favourite/star and rare celebratory accents.

### Dark (after-hours) — optional
- **Night Clay** (`#0C1712`), **Night Lift** (`#132219`), **Night Shade** (`#06100B`), **Night Light** (`#1C3327`), **Mint Signal** (`#7DE0BB`), **Night On-Signal** (`#04110C`). Same anatomy, inverted light pair. Do not simply darken the light tokens; the paired highlight must stay the lighter of the two.

### Named Rules
**The Light-from-the-Left Rule.** One light source, always top-left. Raised surfaces cast `+x +y` shade and `-x -y` light; inset surfaces invert exactly. Never mix directions on one screen — inconsistent light is what makes neumorphism look broken.

**The Ten-Percent Forest Rule.** Forest green covers no more than roughly 10% of any screen. Its rarity is what makes a single "On" button feel like an event.

**The No-Black Rule.** Never use pure black or pure white as a large surface. Ink is `#1E2320`; the brightest surface is `#FAFAFC`; the canvas is `#F0F0F3`.

## Typography

**Display Font:** Sora (with Manrope, sans-serif)
**Body Font:** Manrope (with sans-serif)
**Label/Data Font:** Manrope, tabular numerals

**Character:** Sora gives the headings a quiet geometric confidence — round enough to belong on a soft surface, precise enough for an operations tool. Manrope keeps long labels and tables open and friendly. The pairing is deliberately low-drama: the material provides the personality, not the type.

### Hierarchy
- **Display** (700, 40px / 1.05, -0.03em): Page title and the one number that matters most on a view (e.g. net kWh saved today).
- **Headline** (600, 28px / 1.15, -0.02em): Section titles such as "Live Space" and "Energy Analytics".
- **Title** (600, 20px / 1.3, -0.01em): Card titles, device names, zone names.
- **Body** (400, 15px / 1.6): Descriptions and helper text; cap at ~70ch.
- **Label** (600, 12px / 1.2, +0.08em, uppercase): Metric captions, nav group labels, table headers. Always sentence-style words in uppercase, never full sentences.
- **Data** (600, 13px / 1.2, tabular): Deltas, timestamps, unit values and anything that must align in a column.

### Named Rules
**The Number-First Rule.** A metric's value is at least 1.6× the size of its label and is set in Ink, not Muted Stone. If a number and its label compete, the number wins.

**The One-Wide-Tracking Rule.** Letter-spacing is widened only on uppercase labels (+0.08em). Headings tighten (-0.02 to -0.03em); body stays neutral. Never track body copy.

## Layout

A fluid 12-column grid on a 1440px maximum width, with a 32px page margin and 24px gutters. Vertical rhythm snaps to 8px, with 4px only for optical nudges inside controls. The dashboard's primary split is 8/4: a live camera and presence dial occupy the wide column, while device control and the energy dial sit in the narrow column on desktop; both stack to a single column below 1024px.

Density is "comfortable, not airy": cards use 24px internal padding, 24–32px between cards, and 16px between a card's title and its content. Group related controls inside one card rather than scattering small cards, because neumorphic surfaces need breathing room to read as objects. On mobile, the top tab bar becomes a bottom navigation bar of 3–5 icon-and-label pills; the page margin drops to 16px.

## Elevation & Depth

Depth is the entire visual language. There are no borders, no glassmorphism, and no dark panels: every object is the same pale clay as the page and is defined by a pair of soft shadows — a white highlight toward the top-left and a cool grey shade toward the bottom-right. Raised surfaces are interactive cards and buttons. Inset surfaces are wells: inputs, segmented-control tracks, the interior of the presence dial, and pressed buttons.

### Shadow Vocabulary
- **Raised** (`box-shadow: 6px 6px 14px #DDDDE4, -6px -6px 14px #FFFFFF`): Default for cards and secondary buttons.
- **Raised High** (`box-shadow: 10px 10px 24px #DDDDE4, -10px -10px 24px #FFFFFF`): The presence dial housing and a hovered card; reserved for the one hero surface per view.
- **Inset** (`box-shadow: inset 4px 4px 9px #DDDDE4, inset -4px -4px 9px #FFFFFF`): Inputs, segmented tracks, progress grooves, and the inner ring of the dial.
- **Pressed** (`box-shadow: inset 2px 2px 5px #DDDDE4, inset -2px -2px 5px #FFFFFF`): Active/pressed buttons; combine with a 1px downward translate.
- **Accent Halo** (`box-shadow: 6px 6px 16px rgba(198, 150, 108, 0.28), -6px -6px 16px #FFFFFF`): A card that carries a caramel metric; used at most once per screen.

### Named Rules
**The Single Sun Rule.** Highlights always come from the top-left and shades from the bottom-right, at the same offset and blur for a given elevation. Do not flip the light to create variety; vary elevation, not direction.

**The No-Border Rule.** A 1px stroke is a failure of the shadow pair. If a surface is unclear, increase the shadow spread or move it one elevation step — do not add a border.

**The Shadow-Is-Not-State Rule.** Never encode enabled/disabled, on/off, or error solely with shadow depth. Always pair the material change with colour, an icon, or a text label so the state survives low-contrast displays and WCAG review.

## Shapes

The form language is **softly pressed clay**. Containers are squircles with 24px corners (`lg`); the hero dial and icon buttons are perfect circles; inputs and segmented controls use 16px (`md`); every button and chip is a full pill. Nothing is sharp, and nothing is a hard rectangle.

Borders do not exist as decoration. If a shape needs an edge, it is because it is a well (inset) or a raised object — the shadow pair supplies the edge. The recurring silhouette is concentric: an outer raised ring, an inner inset groove, and a circular glyph or metric at the centre. Use that geometry for the presence dial, donut charts, and circular toggles; use squircle cards for everything else.

## Motion & Micro-interaction

Motion is soft and mechanical, like a well-damped button. Hover and press feedback land in 120–160ms; surfaces that enter the view take 260ms and decelerate. Nothing bounces, nothing floats for decoration, and nothing loops except a single slow pulse on the live-connection dot. Pressing a soft button should feel like pushing clay: the shadow inverts to inset and the surface moves down 1px. Honor `prefers-reduced-motion` by removing translation and leaving only opacity changes.

## Voice & Content Strategy

- **Tone of voice:** Calm, precise, and quietly warm. Write like a good barista explaining a machine: no hype, no exclamation marks, no anthropomorphised "AI magic".
- **Capitalization:** Sentence case everywhere — headings, buttons, labels, menu items. Uppercase is reserved for the small `label` type token (e.g. `ENERGY SAVED`), which is a visual device, not a writing style.
- **Terminology:** Use "Space" (not "Room"), "Zone" (not "Region"), "Device" (not "Appliance"), "Occupant" (not "Person"), and "Net saved" (not "Savings"). Keep one word per concept.
- **Button and action labels:** Verb + object, naming the outcome — "Save changes", "Add device", "Start demo". Never "OK", "Submit" or "Go".
- **Empty, loading, and error states:** Empty states say what belongs here and offer the one useful action ("No devices yet. Add a device to begin."). Errors state what failed and the next step; never a bare "Error".
- **Numbers, dates, and units:** Use tabular numerals, a space between value and unit (`12.4 kWh`, `$3.10`, `24 °C`), two decimals only for currency, and relative time ("3m ago") in logs. Clock times use 24-hour `HH:MM`.

## Components

Every component is a piece of the same clay. Lead with the shadow anatomy, then colour and state.

### Buttons
- **Shape:** Full pill (`full`); 48px height for standard, 40px for compact toolbars.
- **Primary:** Forest fill, on-forest text, 12×24px padding, plus a soft raised shadow so the pill sits *on* the clay rather than floating above it. Hover shifts to Forest Soft; press inverts to Pressed and moves down 1px.
- **Secondary:** Clay fill, forest text, raised shadow. This is the default for toolbar actions (heatmap, import, fullscreen, refresh).
- **Ghost:** No shadow, forest or soft-ink text; used inline inside cards. Hover adds a very faint raised shadow, never a background block.
- **Icon:** Perfect 48px circle with a raised shadow and a centred 18–20px line icon. Press becomes inset. Use for close, back, favourite, and video transport.
- **Disabled:** Same shape, text in Muted Stone, shadow reduced to `2px 2px 6px`, no press motion.

### Chips & Segmented Controls
- **Track:** An inset well in Clay Lift with full pill radius; this is the "Hot / Iced" or "Live / History" pattern.
- **Selected:** A raised pill in Clay High with forest text, sitting inside the inset track. Selection is expressed by elevation *and* colour, never by elevation alone.
- **Unselected:** Transparent fill, Soft Ink text; hover lifts to Muted Stone text.
- **Status chip:** Small pill, 8×14px padding, uppercase label token. On = Forest Soft fill with on-forest text; Off = inset clay with Mocha text; Alert = Signal Red text on a pale red inset.

### Cards / Containers
- **Corner Style:** 24px squircle (`lg`); 28px (`xl`) for the hero dial card.
- **Background:** Exactly the canvas colour (`#F0F0F3`) in light mode. Never white, never a gradient.
- **Shadow Strategy:** Raised by default; one Raised High per view for the hero.
- **Border:** None. Ever.
- **Internal Padding:** 24px standard, 20px for dense device rows, 32px for the hero card.
- **Header:** Title in Sora 20px, optional label caption above it in uppercase; a trailing icon button aligned to the right.

### Inputs / Fields
- **Style:** An inset well, 16px radius, Clay Lift fill, 16px horizontal padding, 48px height; labels sit above the well in the uppercase label token.
- **Focus:** The inset deepens slightly and a 2px forest ring is drawn *outside* the well with a 4px offset. Never remove the shadow on focus.
- **Error:** Inset well with Signal Red text and a red helper line below; the well gains a subtle inner red tint, not a red border.
- **Disabled:** Muted Stone text on a flat Clay surface with the inset removed; no hover.

### Navigation
- **Top bar:** Transparent on the canvas, brand lockup left, a raised segmented pill track for tabs, and a status pill right. The active tab is a raised pill inside the inset track (`nav-active`).
- **Status pill:** Small circular dot (slow pulse only when live) plus a label. Live uses Forest Soft; offline uses Signal Red; paused uses Mocha.
- **Mobile:** Convert the tab track into a floating bottom bar: a raised clay slab with 3–5 circular icon wells, 16px from the screen edges.

### Presence Dial (signature)
The centrepiece, adapted from the reference's coffee-cup progress ring. A 220px concentric assembly: an outer Raised High ring, an inner inset groove, and a forest-green conic arc that fills clockwise from 12 o'clock. The centre holds a single glyph (occupancy/leaf/bolt) and a `current / total` readout in Data type, e.g. `3 / 4`. A second, thinner caramel arc may sit inside the groove for "projected savings" — at most one extra arc, never more. This is the only component where a gradient stroke is allowed, and it must stay between Forest Soft and Forest.

### Device Row
A squircle card at rest with the device name (Title), zone caption (Label), live wattage (Data), and a circular power toggle on the right. On = the toggle is forest-filled with an inset ring and a subtle raised shadow; off = an inset clay well with a Mocha icon. A thin inset groove beneath shows the power ramp (0–100%), filled in forest; the percentage is always shown as text too. Delete is a ghost icon that only turns Signal Red on hover.

### Stat Tile
A raised squircle with a 40px icon well, an uppercase label, and a value in Display or Headline with tabular numerals. One tile per view may use the Accent Halo (caramel) to mark the most important derived metric. Do not colour-code every tile; let the green stay rare.

## Do's and Don'ts

### Do:
- **Do** keep all surfaces the same clay colour and separate them only with the paired shadow.
- **Do** keep the light source top-left on every surface, at consistent offsets: `6px/14px` raised, `4px/9px` inset.
- **Do** use forest green for exactly one primary action per view, and keep it under ~10% of the screen.
- **Do** pair every state change with a non-shadow signal (colour, icon, or label), and verify WCAG AA contrast for text.
- **Do** use tabular numerals and space value from unit (`12.4 kWh`).
- **Do** reserve the Raised High elevation for one hero surface per view.
- **Do** keep the palette warm and desaturated: forest, caramel, latte, mocha, clay.

### Don't:
- **Don't** put white cards on the clay canvas, or use glassmorphism, gradients, and dark chrome from the previous Biolume theme.
- **Don't** add 1px borders, dividers, or drop shadows to "fix" a surface — adjust the shadow pair instead.
- **Don't** flip the light direction, or mix raised and flat treatments in the same card.
- **Don't** nest a raised card inside another raised card; inner regions must be inset wells.
- **Don't** use forest green for large backgrounds, body text, or decorative fills.
- **Don't** encode on/off or error only through shadow depth or colour alone.
- **Don't** copy the reference's brand: no Starbucks/coffee-loyalty imagery, no "stars earned", no cup merch.
- **Don't** use more than two weights or two type families on one screen.

## Implementation Notes

This document is the target, not a description of the current UI. `app/static/css/main.css` and the presentation overrides in `app/static/index.html` currently implement the dark "Biolume Canopy" theme; migrating means replacing those tokens and the `glass-panel` / `gradient-border` treatment with the elevation vocabulary above.

Suggested migration order:
1. Add the frontmatter tokens as CSS custom properties on `:root` (`--clay`, `--forest`, `--shadow`, `--highlight`, `--r-lg`, etc.) and load Sora + Manrope.
2. Replace the dark body canvas and gradient atmosphere with the flat `#F0F0F3` canvas.
3. Convert `glass-panel`, `gradient-border`, `stat-tile`, device cards and the top bar to the raised/inset shadow pairs; remove all borders and left accent ribbons.
4. Rebuild the presence dial from the existing occupancy data; reuse the current ring/telemetry values but restyle per the signature component.
5. Restyle the video stage as an inset dark well (the only dark surface allowed) so camera frames read correctly against clay.
6. Keep the existing Tailwind layout utilities; override only colour, radius, shadow and type through the token layer.
