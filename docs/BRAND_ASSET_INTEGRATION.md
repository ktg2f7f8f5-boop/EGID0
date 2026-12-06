# Approved logo integration checklist

## Current finding
The current EGID0 tree has no approved logo file under `public/`. The sidebar renders a text-only `EG` tile and `EGID`; this is a temporary interface mark, not the final logo approved by the project owner.

## Required input
Provide the final approved logo as:
- Preferred: SVG with transparent background and correct embedded/outlined typography.
- Alternative: transparent PNG at least 1600 px on the long edge.
- If available: full-color, monochrome/light, monochrome/dark, and square-icon variants.

Do not remove a watermark from a third-party generated image. Use an original, properly licensed, watermark-free export supplied by the rights holder or recreate the design from authorized source artwork.

## Planned asset paths
- `public/brand/egid-primary.svg` — primary lockup.
- `public/brand/egid-mark.svg` — compact mark.
- `public/favicon.svg` — browser favicon.

Add only variants actually supplied and approved.

## Integration points
1. Sidebar brand lockup and mobile navigation.
2. Sign-in / sign-up surface.
3. Browser favicon and page metadata.
4. Print / PDF header.
5. Empty/loading states where the brand is shown.
6. Light/dark backgrounds, RTL/LTR layouts, and high-density mobile displays.

## Acceptance criteria
- No stretching, cropping, or unintended transparent margins.
- Correct natural aspect ratio and minimum display size.
- Adequate contrast on every supported background.
- No eye, sun, Egypt-map placement, text, or color detail altered from the approved master artwork.
- Verify visually on iPhone Safari, tablet, and desktop after deployment.
- Record asset checksum and source/approval note in release notes.
