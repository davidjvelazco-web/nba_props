---
name: NBA Prop Calculator
description: Night Edition — the late sports edition read off a board.
colors:
  flag-red: "#c8321e"
  lamp-amber: "#e3a21a"
  win-green: "#3fae74"
  loss-red: "#e2563f"
  board-black: "#16181b"
  panel: "#202327"
  flap-black: "#0d0e10"
  rule: "#33373c"
  slate: "#3b3f45"
  chalk: "#f4f4f0"
  halftone-grey: "#c9ccd1"
  mute: "#a3a7ad"
  flag-white: "#ffffff"
typography:
  display:
    fontFamily: "Sofia Sans Condensed, Sofia Sans, sans-serif"
    fontSize: "clamp(3rem, 7vw, 6rem)"
    fontWeight: 900
    lineHeight: 0.86
    letterSpacing: "-0.005em"
  headline:
    fontFamily: "Sofia Sans Condensed, Sofia Sans, sans-serif"
    fontSize: "clamp(2.6rem, 6vw, 4.6rem)"
    fontWeight: 900
    lineHeight: 0.9
  figure-flap:
    fontFamily: "Sofia Sans Condensed, Sofia Sans, sans-serif"
    fontSize: "3.9rem"
    fontWeight: 800
    lineHeight: "4.9rem"
    fontFeature: "\"tnum\""
  figure-agate:
    fontFamily: "Sofia Sans Condensed, Sofia Sans, sans-serif"
    fontSize: "2.6rem"
    fontWeight: 900
    lineHeight: 1.05
    fontFeature: "\"tnum\""
  title:
    fontFamily: "Sofia Sans Condensed, Sofia Sans, sans-serif"
    fontSize: "1.35rem"
    fontWeight: 900
    letterSpacing: "0.02em"
  board:
    fontFamily: "Sofia Sans Condensed, Sofia Sans, sans-serif"
    fontSize: "1.08rem"
    fontWeight: 700
    letterSpacing: "0.03em"
    fontFeature: "\"tnum\""
  deck:
    fontFamily: "Sofia Sans, sans-serif"
    fontSize: "1.15rem"
    fontWeight: 600
    lineHeight: 1.4
  body:
    fontFamily: "Sofia Sans, sans-serif"
    fontSize: "0.95rem"
    fontWeight: 500
    lineHeight: 1.4
  label:
    fontFamily: "Sofia Sans Condensed, Sofia Sans, sans-serif"
    fontSize: "0.82rem"
    fontWeight: 800
    letterSpacing: "0.08em"
  caption:
    fontFamily: "Sofia Sans, sans-serif"
    fontSize: "0.8rem"
    fontWeight: 600
rounded:
  none: "0px"
  sm: "3px"
  full: "50%"
spacing:
  hair: "2px"
  xs: "4px"
  sm: "0.6rem"
  md: "1rem"
  lg: "1.4rem"
  xl: "2rem"
components:
  button-primary:
    backgroundColor: "{colors.flag-red}"
    textColor: "{colors.flag-white}"
    typography: "{typography.label}"
    rounded: "{rounded.sm}"
  flag-bar:
    backgroundColor: "{colors.flag-red}"
    textColor: "{colors.flag-white}"
    height: "3.5rem"
  flap-cell:
    backgroundColor: "{colors.flap-black}"
    textColor: "{colors.chalk}"
    typography: "{typography.figure-flap}"
    rounded: "{rounded.sm}"
    width: "3.4rem"
    height: "5rem"
  flap-cell-amber:
    backgroundColor: "{colors.flap-black}"
    textColor: "{colors.lamp-amber}"
    typography: "{typography.figure-flap}"
    rounded: "{rounded.sm}"
  flap-cell-sm:
    backgroundColor: "{colors.flap-black}"
    textColor: "{colors.chalk}"
    rounded: "{rounded.sm}"
    width: "2.4rem"
    height: "3.5rem"
  odds-cell:
    textColor: "{colors.chalk}"
    typography: "{typography.figure-agate}"
    padding: "0.7rem 1rem 0.8rem 0"
  section-head:
    textColor: "{colors.chalk}"
    typography: "{typography.title}"
    padding: "0.45rem 0"
  status-flag:
    backgroundColor: "{colors.panel}"
    textColor: "{colors.chalk}"
    typography: "{typography.body}"
    rounded: "{rounded.none}"
  status-flag-out:
    backgroundColor: "{colors.flag-red}"
    textColor: "{colors.flag-white}"
  status-flag-warn:
    backgroundColor: "{colors.lamp-amber}"
    textColor: "{colors.flap-black}"
  status-flag-win:
    backgroundColor: "{colors.win-green}"
    textColor: "{colors.flap-black}"
  status-flag-info:
    backgroundColor: "{colors.slate}"
    textColor: "{colors.flag-white}"
  tab:
    textColor: "{colors.mute}"
    typography: "{typography.label}"
  tab-active:
    textColor: "{colors.lamp-amber}"
  board-cell:
    textColor: "{colors.chalk}"
    typography: "{typography.board}"
    padding: "0.55rem 0.6rem"
---

# Design System: NBA Prop Calculator

## Overview

**Creative North Star: "Night Edition"**

The late sports edition, read off a board. The page is set like a newspaper's final-edition sports front laid over a split-flap departures board: a red flag bar for a masthead, a condensed headline for the player, and the projection set against the line as flap-cell figures. Everything below that headline is agate: ruled boards of small, dense, tabular figures, opened by a heavy chalk rule over a hairline. Density is high and calm; the eye moves down the page in bands, never across a grid of tiles.

The world is matte and flat. Depth comes from the stack of rules, the darker flap cells, and a single halftone histogram (the Line strip), never from shadows or floating panels. Colour is scarce and semantic: amber is the model's number and anything live, flag red is the masthead, the primary action and Out, green appears only when something is won.

This is a Streamlit app, and the system is written for that. Widgets (inputs, selects, toggles, radios, buttons, tabs, expanders, dataframes) belong to Streamlit; they are styled by `.streamlit/config.toml` theme values and by one injected stylesheet (`ui.CSS`) that targets Streamlit's `data-testid` hooks. Everything Streamlit cannot draw (headline, flap figures, Line strip, odds row, section heads, status flags, boards, live state, empty state) is an HTML block from `ui.py`, rendered with `st.html()`, scoped under the `.np` class and driven by the `:root` custom properties. New surfaces extend one of those two layers; they do not add a third.

The world explicitly refuses the category default of a dark SaaS dashboard: rounded KPI cards, neon green and red, and the same panel repeated down the page.

**Key Characteristics:**
- Matte board-black ground, chalk type, colour only where it carries meaning.
- Sofia Sans Condensed (self-hosted, 100–900) for headlines, figures, labels and boards; Sofia Sans for sentences.
- Thick-over-thin rules open every band; hairlines separate rows.
- Split-flap figure cells with a seam for the headline numbers.
- Halftone dot histogram for the distribution of outcomes.
- Tabular numerals everywhere a number can line up with another.
- Square, 3px-at-most corners on everything except the live lamp.

## Colors

A night palette: four neutrals of matte black and chalk, two signal lamps, and one earned green.

### Primary
- **Flag Red** (flag-red): the masthead flag bar across the top, the primary action (Save prop, Check results), Streamlit's primary widget accent (radio, toggles), the Out status flag, and the projection diamond on the Line strip. It is a flag, not a highlight.

### Secondary
- **Lamp Amber** (lamp-amber): the projection figure, over-outcome halftone dots, the active tab and its 3px underline, live state and the live lamp, pending results, links, text selection, caret and every focus ring. Amber means "the model's number, or what is live or in focus".

### Tertiary
- **Win Green** (win-green): positive edge, a hit, positive profit, and the Saved and Results confirmations. Nothing else.
- **Loss Red** (loss-red): negative edge, a miss, and Out cells in boards. A lighter, warmer red than Flag Red so a loss never reads as the masthead.

### Neutral
- **Board Black** (board-black): the page ground and Streamlit's background; also the knockout border around the projection diamond.
- **Panel** (panel): the left rail (sidebar) and the body of a status flag; Streamlit's secondary background.
- **Flap Black** (flap-black): the face of a flap cell, one step darker than the board so figures read as set into it. Also the text on amber and green fills.
- **Rule** (rule): every hairline: row dividers, tab-list baseline, flap-cell outline, odds-row column dividers, widget borders.
- **Slate** (slate): the Info status flag tab and the scrollbar thumb.
- **Chalk** (chalk): primary text, figures, and every heavy rule (3px band openers, 5px page-head openers, the Line rule).
- **Halftone Grey** (halftone-grey): under-outcome dots in the Line strip and its key.
- **Mute** (mute): labels, decks, captions, axis ticks, notes, inactive tabs, void rows.
- **Flag White** (flag-white): text on the flag bar and on Flag Red / Slate fills only.

### Named Rules
**The Lamp Rule.** Amber marks the model's number and whatever is live or focused. It is never decoration, never a heading colour, never a border on a container.

**The Earned Green Rule.** Green appears only on a positive edge, a hit, positive profit or a successful save. A neutral or informational state is never green.

**The Two Reds Rule.** Flag Red is identity and action; Loss Red is a bad outcome. Do not swap them.

## Typography

**Display Font:** Sofia Sans Condensed (with Sofia Sans, sans-serif), self-hosted at `static/fonts/SofiaSansCondensed.woff2`, variable 100–900
**Body Font:** Sofia Sans (with sans-serif), self-hosted at `static/fonts/SofiaSans.woff2`, variable 100–900

**Character:** A condensed sports-page grotesque, set heavy and in capitals, does the shouting and the counting; its normal-width sibling sets the sentences in quiet agate. One family, two widths, so the page stays a single voice.

### Hierarchy
- **Display** (900, clamp(3rem, 7vw, 6rem), 0.86, uppercase): the player name on the Prop page and the page name on Saved props. One per page.
- **Headline** (900, clamp(2.6rem, 6vw, 4.6rem), 0.9, uppercase): empty and blocked states ("Pick a player", an Out player's name).
- **Figure, flap** (800, 3.9rem in a 5rem cell; 2.7rem small; 2.8rem on phones): the projection-vs-line figures and the record.
- **Figure, agate** (900, 2.6rem, 1.05; 2.1rem on phones): odds-row values (P(Over), P(Under), edge, minutes, hit rate, profit).
- **Title** (900, 1.35rem, uppercase, 0.02em): section heads inside the main column. Streamlit headings use the condensed face at 900/800 via theme `headingFontWeights`.
- **Board** (700, 1.08rem, uppercase, 0.03em): table cells in ruled boards.
- **Deck** (Sofia Sans 600, 1.15rem, 1.4): the one-line deck under the display name; the key fact inside it is chalk 700.
- **Body** (Sofia Sans 500, 0.92–0.95rem, 1.4): status-flag text, board note columns, odds-row sub-lines (0.85rem). Streamlit's base size is 15px.
- **Label** (800, 0.82rem, uppercase, 0.08–0.12em): widget labels, tabs (1.02rem), expander summaries, buttons, odds-row and figure labels, board headers (0.78rem, 0.12em).
- **Caption** (Sofia Sans 600, 0.8rem): Line strip axis and key.

### Named Rules
**The Two Widths Rule.** Condensed for anything counted, named or labelled; normal width for anything read as a sentence. A sentence is never set in condensed capitals.

**The Tabular Rule.** Every `.np` block sets `font-variant-numeric: tabular-nums`; figures in a column must align.

## Layout

Two columns, Streamlit's own: a left rail (sidebar, Panel) holding the inputs, and a wide main column capped at 1240px with 5rem top padding to clear the 3.5rem flag bar. Inside the main column the page is a single vertical stack of bands, each opened by a rule: page head (display name left, flap figures right, bottom-aligned), Line strip, odds row, primary action, then tabs whose panels are section heads over ruled boards.

Spacing rhythm is small and steady: 2px between halftone columns, 4px between flap cells, 0.45–0.6rem inside heads and cells, 1rem between a band's rule and its content, 1.4rem between bands and between flap figures, 2rem as the widest gap (head columns). The odds row is an even 4-up grid with hairline column dividers; with fewer cells each column caps at 15rem.

At 760px and below: the page head stacks (figures under the name, left-aligned), flap cells shrink to 2.5 × 3.7rem, the odds row becomes 2 × 2 with hairlines between, the Line strip shortens to 8rem, tab gaps tighten, the flag-bar title centres and the matchup line drops. Boards stop being tables: each row becomes a wrapped flex line with the lead cell (or the first two, for `lead2` boards) as the row's title, the result pushed right, and every other cell prefixed by its column name in small mute capitals.

### Named Rules
**The Bands Not Tiles Rule.** Content stacks in full-width ruled bands. Figures sit side by side only inside a band (head figures, odds row); never as a grid of separate cards.

## Elevation & Depth

Flat. There are no drop shadows. Depth comes from tone and line: Flap Black cells set into Board Black, Panel for the rail and status flags, chalk heavy rules over Rule hairlines. The flap cell's horizontal seam (2px black, 1px at 55% opacity on small cells) is the only illusion of a physical layer.

### Shadow Vocabulary
- **Lamp halo** (`box-shadow: 0 0 0 3px rgba(227,162,26,.25)`): a soft ring around the live lamp only, so it reads as lit.

### Named Rules
**The Matte Board Rule.** Nothing floats. If a block needs separating, give it a rule or a darker tone, not a shadow.

## Shapes

Square by default. Flap cells and Streamlit widgets and buttons take 3px (theme `baseRadius` and `buttonRadius`); chart bars take 2px top corners. Navigation links, status flags, rules and boards are 0. The only round shapes are the live lamp (a circle) and Streamlit's own toggle and radio controls. Rules carry the form: 5px chalk over page heads and empty states, 3px chalk over bands, odds row bottoms and sidebar headings, 1px Rule for everything else. The projection marker is a diamond (an 18px square rotated 45°, Flag Red, with a 3px Board Black knockout).

### Named Rules
**The Thick-Over-Thin Rule.** Every band opens with a heavy chalk rule and closes or divides with a 1px hairline. Weight says "new section"; hairline says "next row".

## Components

Widgets are Streamlit's and are styled through theme config and `data-testid` selectors; custom blocks come from `ui.py` via `st.html()`.

### Buttons
- **Shape:** gently squared (3px).
- **Primary:** Flag Red fill, white condensed label, uppercase, 0.08em tracking, full width of its column (Save prop, Check results).
- **Secondary:** Streamlit's default bordered button in the same condensed uppercase label (Delete).
- **Focus:** 2px Lamp Amber outline, 2px offset, on every focusable element.

### Navigation (Flag Bar)
- **Style:** Streamlit's header recoloured to a 3.5rem Flag Red bar. App name at the left in condensed 900 capitals; page links in condensed 800 capitals with 0.06em tracking.
- **States:** the current page gets a 3px white underline; links are square (radius 0).
- **Context:** the game date and matchup sit at the right of the bar on the Prop page.
- **Mobile:** the title centres at 1.1rem and the matchup line is hidden.

### Tabs
- Condensed 800 capitals, Mute; hover to Chalk; the selected tab is Lamp Amber with a 3px amber underline over a 1px Rule baseline. 1.8rem gap (0.9rem on phones).

### Inputs / Fields
- **Style:** Streamlit inputs with visible 1px Rule borders and 3px corners on Board Black; labels in Mute condensed capitals above.
- **Focus:** amber caret; Streamlit's focus treatment plus the amber focus ring.

### Flap Figures (signature)
Each character of a figure sits in its own Flap Black cell (3.4 × 5rem, 1px Rule outline, 3px corners) with a horizontal seam at half height; decimal points and minus signs get a narrow cell without the seam. The projection is set in amber, the line in chalk, separated by a Mute "vs". A small size (2.4 × 3.5rem) serves the live panel and the record. Labels sit under the figures, right-aligned (left-aligned when the head is bare). The cells are `aria-hidden`; the figure group carries an `aria-label`.

### Line Strip (signature)
A halftone histogram of the stat's outcome distribution, 9.5rem tall, opened by a 3px chalk rule. Each outcome is a column of 5px-grid dots: Halftone Grey under the line, Lamp Amber over it. A 4px chalk rule stands at the line with "LINE n" in condensed 900 beside it (flipping left near the right edge); the projection is a Flag Red diamond on the baseline. Mute axis ticks and a key (under, over, projection) sit beneath. Live mode re-sets the same strip with the current total plus the remaining distribution.

### Odds Row
An agate row of up to four cells under a 3px chalk bottom rule: Mute condensed label, a large condensed figure (green for a positive edge, loss red for negative, amber where the value is live or the model's), and a short Mute sub-line in Sofia Sans.

### Section Head
Condensed 900 title left, a Mute note right, between a 3px chalk rule and a 1px hairline. Opens every sub-section in tabs and on Saved props.

### Status Flag
A Panel strip with a hairline border and a coloured tab at the left holding a condensed capital word: Out (Flag Red), warn/Returning/Minutes cut (Lamp Amber, dark text), Saved/Results (Win Green, dark text), Info (Slate). Message in Sofia Sans to the right. Square, announced with `role="status"`.

### Board
A ruled table in condensed uppercase: Mute 0.78rem headers, 1px Rule row dividers, numeric columns right-aligned, prose note columns in Sofia Sans that wrap. Result states colour the result cell: hit green, miss loss red, pending amber, void/push mute; a small amber LIVE tag can follow a name. On phones each row stacks as described in Layout.

### Live State
A condensed capital line: an amber lamp (11px circle with its halo), the game state in amber and the score and minutes in Mute. When final, the lamp goes and the state turns chalk.

### Empty State
A 5px chalk rule over a headline-size condensed title and one Mute sentence, max 44rem wide.

### Charts
Altair charts take the world through `chart_theme`: transparent ground, Sofia Sans, Mute axis labels, Rule domain and ticks, no view stroke. Over bars amber, under bars dark grey, the line as a 3px chalk rule.

## Do's and Don'ts

### Do:
- **Do** open every new band with a 3px chalk rule and separate its rows with 1px Rule hairlines (5px for a page head or empty state).
- **Do** set every headline figure as flap cells, projection amber and line chalk.
- **Do** keep amber for the model's number, live state, active tab and focus; green only for a positive edge, a hit or a save.
- **Do** put new tabular data in a ruled board via `ui.board` / `ui.board_df`, so it inherits the phone stacking.
- **Do** style Streamlit widgets through `.streamlit/config.toml` first and the injected stylesheet second; build anything Streamlit cannot draw as an `st.html()` block under `.np` using the `:root` custom properties.
- **Do** keep corners at 3px or square, and show a 2px amber focus ring on everything focusable.

### Don't:
- **Don't** use rounded KPI cards, neon green and red, or the same panel repeated down the page.
- **Don't** add drop shadows or floating panels; the lamp halo is the only glow.
- **Don't** set sentences in condensed capitals, or figures in the normal-width face.
- **Don't** use Flag Red for a bad outcome or Loss Red for identity and action.
- **Don't** hard-code new colours in blocks; add a `:root` custom property and mirror it in the theme config.
