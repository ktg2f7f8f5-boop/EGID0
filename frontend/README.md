# EGID Frappe API client

The adapter uses Frappe's same-origin session cookie and CSRF header. It does not persist credentials or API tokens in browser storage.

Example after the frontend extraction milestone:

    const egidApi = window.EGIDFrappeClient.create({ basePath: "" });
    const context = await egidApi.getContext();
    const assets = await egidApi.listPublishedAssets({ city: "العاشر من رمضان" });

The adapter is not yet included by the legacy root index.html. It must be wired only after a same-origin staging route, session behavior, CSRF handling and browser integration tests are available.
