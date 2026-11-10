---
version: 1
slug: "app-py"
primary_target: "app.py"
related_targets: []
---

# Surface brief: NBA Prop Calculator app (app.py — Prop and Saved props pages)

Mode: Operate. Users check a prop at a desk before games, on a phone at the sportsbook counter, and during live games at night. Job: read projection vs line, then the reasoning behind it, then save the prop. Constraints: Streamlit (theme config + injected CSS + st.html blocks); every existing number, control, toggle and behavior stays; must work at phone width. User avoids: walls of tables and toy-like big blocks. Peers named: betting research tools, broadcast/league pages.

## Direction contract

THESIS: Night Edition: the late sports edition read off a board. The projection is set against the line as a headline figure. It refuses the category default of a dark SaaS dashboard: rounded KPI cards, neon green/red, and the same panel repeated.

OWN-WORLD: Matte board black (#16181b) ground, panel #202327, rule #33373c, chalk-white type #f4f4f0, lamp amber #e3a21a for the projection and live state, flag red #c8321e for the section flag bar and Out. A win green appears only on positive edge or a hit. Sofia Sans Condensed for headlines and figures, with Sofia Sans for agate text. Thick-over-thin rules, flap-cell figures with a split seam, a halftone dot histogram, tabular numerals, square corners at 2–3px.

STORY: The user sees the player and the number against the line within one second. They read the over/under odds and the edge in one agate row, follow how the projection was built if they want to, and save the prop. Live games turn the figures amber and refresh in place.

FIRST VIEWPORT: Red flag bar across the top: app name, Prop and Saved props navigation, game date and matchup. Left rail with the inputs. In the main column:
- the player name as a condensed 96px-class headline, with a one-line deck under it (stat, matchup, minutes, teammates out);
- flap-cell figures for PROJECTION vs LINE, right-aligned, with the projection in amber;
- the Line strip: a halftone distribution, a heavy white rule at the line, and a red diamond at the projection;
- an agate odds row: P(Over), P(Under), fair odds, edge;
- the Save action directly beneath that row.

FORM: Grounded fusion "Night Edition" (the user's steered mix of The Sports Agate, grounded #6, and the Split-Flap Board challenger), chosen on re-roll. seed:eace10aba4e24245. Signature move: the projection vs line flap figures above the halftone Line strip. Live mode re-sets the same strip with the current total and the remaining distribution.

FINISH: unreviewed and undocumented is unfinished; this build ends with the finish review, the verdict, DESIGN.md, and every shipping raster carrying its provenance
