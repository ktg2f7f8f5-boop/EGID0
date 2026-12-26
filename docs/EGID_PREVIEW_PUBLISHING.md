# Preview publishing

The working interface is served by Frappe from `frappe_app/egid_core/www/index.html`. It needs a Frappe site: requests, sign-in and editable content do not work from a static copy.

GitHub Pages can show only static files, so a Pages address is never evidence that EGID works. Use a private Frappe trial site to show the project to others.

- After a change to the interface, update the service worker cache version. A test checks it.
- A green check run is not a deployment and not a production certification.

The earlier text about the root page and the React preview stays in the git history.
