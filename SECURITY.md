# Security model and reporting

Open Mind Lamp is a local experimental appliance. Unique WPA2 credentials and an
independent bearer token restrict access; USB physical access is the onboarding
and recovery trust channel. Default HTTP and NVS are not encrypted end-to-end or
at rest. Use trusted local networks; never port-forward the administrative service.
No cloud or update endpoint is contacted by the running lamp.

The dashboard stores its token only in tab-session storage. Theme/interface
preferences and minimal used-study-slot markers are browser-local; raw recordings
and API responses are not cached by a service worker. Firmware serves assets and
API responses with `Cache-Control: no-store`. Local HTTP supports a home-screen
shortcut, not a secure-context offline PWA.

Remove tokens, passwords and private recordings from reports and screenshots.
For a sensitive issue, use the repository's available private reporting channel
or arrange private contact with the maintainer before publishing exploit details.
General bugs can use the supplied issue template. Full flash backups are private
recovery material, not release assets or diagnostic attachments.
