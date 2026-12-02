# RTL-FM Transcriber

Home Assistant app (formerly add-on) that captures FM radio via RTL-SDR, transcribes with Whisper, and publishes to MQTT.

Optimized for emergency services (public safety) radio monitoring on VHF (150-174 MHz) and UHF (421-512 MHz) bands using narrowband FM (12.5 kHz channels).

Requires Home Assistant 2023.11 or newer, on amd64 or aarch64.

## Installation

[![Add this repository to Home Assistant](https://my.home-assistant.io/badges/supervisor_add_addon_repository.svg)](https://my.home-assistant.io/redirect/supervisor_add_addon_repository/?repository_url=https%3A%2F%2Fgithub.com%2Fsneak-it%2Fha-rtl-fm-transcriber)

Or by hand:

1. Go to **Settings → Apps → Install app** (before 2026.2: **Settings → Add-ons → Add-on Store**)
2. Open the **⋮** menu (top right) → **Repositories**
3. Add `https://github.com/sneak-it/ha-rtl-fm-transcriber` and close the dialog
4. Find "RTL-FM Transcriber" and click **Install**

Installing downloads a prebuilt image, so it takes seconds rather than minutes.

## Configuration

Every option is documented in [DOCS.md](rtl-fm-transcriber/DOCS.md), which is
also what the app's Documentation tab shows in Home Assistant.

## Repository layout

`repository.yaml` at the root marks this as an app repository; everything the
app ships lives in [rtl-fm-transcriber/](rtl-fm-transcriber/), and the tests,
lint config and workflows at the root are development-only.

The operational code is `rtl-fm-transcriber/rtl_fm_transcriber/`, one concern per
module; `transcriber.py` is a thin entry-point shim. Segmentation rules are a
pure function in `transmission.py`, so they are tested against synthetic chunk
sequences without an RTL-SDR dongle or a Wyoming server.

## Development

```bash
pip install -r rtl-fm-transcriber/requirements.txt -r requirements-dev.txt
ruff check .
pytest -q
```

## Releasing

The Supervisor pulls the image tag matching `version` in
`rtl-fm-transcriber/config.yaml`, and offers that version as soon as it reaches
`main`, so the images must be published before merging:

1. On the release branch, bump `version` in `rtl-fm-transcriber/config.yaml` and
   update the changelog
2. Run the Release workflow on that branch (Actions, Release, Run workflow) with
   the same version
3. The first time an image name is pushed, set its GHCR package to public
4. Merge to `main` once CI's "Image for this version is public" check passes
5. Publish a GitHub release with that version as its tag; the workflow skips
   images that already exist

The release workflow refuses to run if the version given and the manifest
version differ, and never overwrites a published version.
