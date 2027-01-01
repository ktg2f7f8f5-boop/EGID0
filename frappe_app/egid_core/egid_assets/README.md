# EGID Assets

Industrial land, factories, warehouses and workshops.

## Records

This module owns no records of its own. The canonical records stay in EGID Core, so names, links and permissions never have two sources:
`EGID Industrial Asset`, `EGID Asset Inquiry`, `EGID Asset Data Source`, `EGID Asset Review Step`.

## Rules

- Rules: `asset_steps.py` (checks, supervisor, owner), `api/v1/assets.py` (public list, plot sheet, CAD and coordinates), `api/v1/cad.py`.
- Nothing is published before the supervisor and the owner approve. A parcel boundary is never shown as verified before an approved survey review.

## Tests

`test_asset_steps.py`, `test_stage4_assets_gis.py`, `test_requirement_matches.py`
