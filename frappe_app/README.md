# EGID Core Frappe App (integration scaffold)

This is the first backend foundation for the EGID Unified Core branch. It is an independent custom app for Frappe Framework; it is not a fork of Frappe and does not yet represent a production-ready system.

## Install into a bench

From a compatible Frappe bench, clone this repository or make the repository available locally, then install the Python package from this directory:

    ./env/bin/pip install -e ./frappe_app
    bench --site <site-name> install-app egid_core
    bench --site <site-name> migrate

The app package is under frappe_app/egid_core. Confirm the Frappe major version and run the test suite on a clean disposable site before using operational data.

## Initial vertical slice
- EGID Industrial Asset: verification and publication state are separate; publication is rejected unless verified and reviewed.
- EGID Asset Inquiry: authenticated inquiry creation linked only to verified and published assets.
- API methods: bootstrap context, published asset listing, authenticated inquiry submission.

## Important limitations
- This scaffold is not deployed or connected to the public GitHub Pages preview.
- Role provisioning, complete DocType permission matrix, rate limiting, notification delivery, full audit policy, document handling and the remaining EGID modules are still to be implemented and tested.
- Do not use real client data until security, permissions, backups and acceptance tests pass.
