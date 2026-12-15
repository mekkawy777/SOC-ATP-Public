# Primary browser evidence

PASS: readiness, sample inference, search, incident selection, SHAP, risk sort, CSV export, navigation and theme switching.

PASS: no page overflow at 1440, 1280, 1024, 768 and 390 px in both themes. Non-local browser requests were blocked. No external requests or page errors were observed.

## Fresh archive lifecycle

A new extraction under a separate workspace directory created its own Python
environment with setup.sh and compiled a production Next.js build. All three
launcher files retained their executable bits. The primary launcher reached
FastAPI readiness through the Next.js proxy. Duplicate start reused the same
instance. Stop removed the listener. The Streamlit backup answered its health
endpoint and stopped. Immediate restart initially exposed a port preflight
issue with recently closed sockets. The preflight now uses SO_REUSEADDR, and
the original project successfully started again on the same ports.
