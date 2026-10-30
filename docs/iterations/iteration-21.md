# Iteration 21 — Installable Threadline app

**Date:** 2026-10-30

## Goal

Provide an app-like installation path without duplicating Threadline's React UI or FastAPI behavior in a second codebase.

## Changes

- Added the PWA manifest, app icons (192px and 512px), Apple home-screen metadata, and a service worker.
- Added a browser install prompt with an iOS/browser-menu fallback message.
- Service worker caches the app shell and static assets only. It bypasses `/api/` entirely so personal memory and API responses are never put in its cache.
- Documented installation and limitations in README, feature guide, and SRS.

## Acceptance and verification

- Frontend production build: passed.
- FastAPI test client returned HTTP 200 for `/manifest.webmanifest`, `/sw.js`, and both PNG icon routes; the manifest parsed with `display: standalone` and the service worker contains the `/api/` bypass.
- `python -m compileall -q backend/app` and `git diff --check`: passed (Git reports line-ending normalization notices only).
- Installation requires HTTPS on remote hosts (localhost is suitable for development). The existing backend must be running and reachable. API functionality is unavailable offline by design.
- This is an installable PWA, not a native Android/iOS package.

## Known limits

No offline write queue, push notifications, background synchronization, native app store packaging, or independent mobile backend is included. The same Threadline backend and feature set are reused.
- Updated visible Agent Lab language to identify prototypes accurately instead of claiming AGI, proven autonomy, or an always-on Nebius job.
