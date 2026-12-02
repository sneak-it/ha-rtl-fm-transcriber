# Changelog

## 1.6.0

### Breaking

- **`audio_public_www` is removed.** It wrote recordings to Home Assistant's
  `www` folder, which is served at `/local/` with no authentication. Recordings
  now always go to `/media`, and the add-on no longer maps the Home Assistant
  configuration folder, which holds `secrets.yaml`. Files it already wrote stay
  public until deleted: remove `/config/www/radio-audio`. For inline playback,
  install the [Radio Transcription Card](https://github.com/sneak-it/ha-radio-transcription-card)
  from the Marketplace; it plays signed links.

### Added

- **`noise_squelch`, off by default.** When `squelch` opens on an idle channel,
  its hiss counts as voice, so recordings run to `max_transmission_duration` as
  static with the call buried inside, and a call arriving late is cut off by
  the cap. With `noise_squelch` set (5 is the suggested start), audio also has
  to be quieter than idle-channel hiss above the voice band, the way a
  scanner's noise squelch works. On two recordings from a live channel this
  removed 75 and 104 seconds of static, and Whisper recovered a town, address
  and age it had dropped. It is switched off while `bandpass_filter` is off,
  since its reference level is measured through that filter.
- A warning when a transmission hits `max_transmission_duration`.

### Changed

- **Audio is 9 dB louder**, with a limiter instead of clipping. Voice
  demodulated near -30 dBFS, below the level Whisper expects; at the new level
  it transcribed addresses and unit names it had garbled. Recordings play
  louder too.
- **The bandpass highpass is now 4th order** (two passes of `bandpass_low`), so
  the CTCSS tone under the voice no longer reaches Whisper or recordings.
- **One multi-arch image** (`ghcr.io/sneak-it/rtl-fm-transcriber`) replaces the
  per-architecture image names in `config.yaml`, following Home Assistant's
  current app build tooling. The image now carries the `io.hass.*` app labels.
- **1.5.0 and 1.6.0 are marked as breaking versions**, so installs are not
  updated across them automatically.
- The MQTT broker is declared as wanted rather than needed. The add-on never
  read broker details from the Supervisor, so the 1.5.0 note that it did was
  wrong; any broker set in the options works, as before.

### Fixed

- Stopping the add-on while a transcription was pending waited up to 35 s
  before stopping `rtl_fm`, past the Supervisor's 10 s stop timeout, so the
  container could be killed with the dongle still claimed. The pipeline now
  stops first, then pending transcriptions get the remaining time.

## 1.5.0

Production-readiness release. Behaviour changes, so read the breaking notes
before updating.

### Breaking

- **Voice detection is now squelch-gated.** `rtl_fm` writes zeros while the
  squelch is closed, but detection treated "quieter than the baseline" as
  voice, making digital silence the most voice-like input possible. Depending on what the air
  sounded like at startup, that either streamed endless silence to Whisper or
  never detected anything at all. A chunk now counts as voice when rtl_fm is
  passing real audio, and **`squelch` is the sensitivity knob**: raise it to
  ignore noise, lower it to catch weaker transmissions.
- **Removed options** `vad_threshold`, `vad_baseline_window` and
  `vad_recovery_seconds`. The first two belonged to the old baseline detector.
  `vad_recovery_seconds` and `silence_timeout` were assigned to each other's
  attributes and only one was ever read; `silence_timeout` is now the single
  silence setting.
- **Removed options** `chunk_duration` and `debug_audio`, which nothing read.
- **`squelch` must be at least 1 and `bandpass_high` below 6000.** A squelch of
  0 turns the `rtl_fm` squelch off, leaving nothing to detect a transmission
  with, and `sox` exits on a filter frequency above half the 12 kHz capture rate.
- **Recordings moved to `/media/radio-audio`.** `/config/www` is served at
  `/local/` with no authentication, so recorded public-safety traffic was
  downloadable by anyone who could reach Home Assistant. `/media` is served only
  through authenticated endpoints and is what the `media-source://` URI in the
  MQTT payload always claimed. Set `audio_public_www: true` to keep the old
  location, needed only for inline `<audio>` playback in a markdown card.
- **The audio sensor's entity is recreated.** Its `unique_id` was
  `rtl_fm_<freq>_audio_audio`; the doubled suffix is fixed. The old retained
  discovery payload is cleared on startup so Home Assistant drops the stale
  entity rather than leaving an orphan.
- **`host_network` removed.** The add-on only makes outbound connections.
- **Installable as a custom add-on repository.** The repository now has the
  `repository.yaml` the Supervisor requires, and the add-on lives in its own
  folder alongside it. Add the GitHub URL under Settings, Add-ons, Add-on store,
  Repositories.
- **The add-on now installs from prebuilt images** published to GHCR per release,
  instead of being built on each user's machine.
- **`armv7` is no longer a supported architecture.** Home Assistant stopped
  publishing 32-bit ARM base images after Alpine 3.22 and its build tooling only
  accepts `amd64` and `aarch64`, so the add-on cannot be built for armv7 on a
  current base. 64-bit installs are unaffected.
- **Home Assistant 2023.11 or newer is now required** (declared via the
  `homeassistant` key). The deprecated `config` folder mapping is replaced with
  `homeassistant_config`, which the Supervisor mounts at `/homeassistant`. Only
  `audio_public_www` uses it; the `/local/` URLs it produces are unchanged, and
  existing recordings stay where they are, since it is the same host folder.
- The `mqtt:need` service is declared, so the Supervisor starts this add-on
  after Mosquitto and can supply broker credentials.

### Fixed, transmission segmentation

- Silence never ended a transmission on the normal data path: the
  `WAITING_FOR_END` state was checked but never assigned, so the only working
  end path was a read timeout that `-E pad` makes rare. Every transmission ran
  to the 120s cap, arriving minutes late with separate transmissions merged.
- Voice chunks arriving during warmup were discarded, and warmup only advanced
  on non-voice chunks, so a strong continuous transmission stalled and lost
  audio.
- The warmup timeout started streaming without connecting to the Wyoming server,
  after which every chunk was dropped and the whole transmission vanished with
  "No transcript".
- The chunk completing warmup was sent and recorded twice, so saved WAVs
  stuttered at every transmission start.
- `max_transmission_duration` was only checked when no voice was present, so a
  stuck-open carrier streamed forever. It is now checked on every chunk, and a
  carrier that outlives it splits into consecutive transmissions instead of
  being truncated.

- `-E pad` was never an option in the `rtl_fm` the add-on ships (2.0.2 ignores
  unknown `-E` values), so `rtl_fm` stopped writing about 1.3s after each
  transmission. When that happened before a full chunk of silence had arrived,
  the transmission stayed open until the next one and was merged into it. It
  now runs with `-t`, which keeps it writing zeros, and a stream that stalls
  mid-transmission ends the transmission.
- `sox` held audio back and released it in bursts of about 1.4s, so every timer
  was that coarse and every transcript that late. Audio now arrives every 130ms.
- `min_transmission_duration` never discarded anything: it was compared against
  a duration that included the silence timeout. It is now compared against
  voiced audio, so squelch flickers no longer reach the speech-to-text server.
- The MQTT `timestamp` and the recording filename were the time the transcript
  came back; they are now the time the transmission began.

### Fixed, connections and shutdown

- TCP connections to the Wyoming server leaked on every transmission and every
  retry, eventually exhausting sockets on a busy channel.
- The Wyoming connect timeout was accepted and logged but never applied, so an
  unreachable host blocked for the OS TCP timeout while audio piled up.
- Waiting for a transcript blocked audio capture for up to 30s and skewed the
  timers for the following transmission. Transcription now runs in the
  background, and the configurable `wyoming_read_timeout` is finally used.
- Discarding a too-short transmission left the server holding orphaned audio.
- Pipeline teardown waited for an EOF that `-E pad` never produces, so every
  restart and every add-on stop burned a 10s timeout; a second drain could hang
  the add-on outright instead of restarting it.
- Two stderr reader tasks leaked on every pipeline restart.
- Restart backoff was unreachable: an unplugged or claimed dongle looped at 1s
  forever. Backoff now only resets after a pipeline has actually run.
- Audio was written to `sox` without backpressure, so a stall grew memory
  without bound.
- MQTT reconnection raced paho's own network thread and tore down connections
  that had just succeeded, and it blocked the event loop for up to 3s.
  Connectivity is now tracked through callbacks and reconnection left to paho.
- A briefly-unavailable broker at startup killed the add-on; startup now retries
  and then continues.
- SIGTERM was ignored, because Python runs as PID 1. Every stop or update waited
  out Docker's kill timeout and then SIGKILLed, leaving the USB device in a bad
  state. Stops are now clean.
- A fixed MQTT `client_id` meant two instances on different frequencies
  disconnected each other repeatedly.

### Fixed, other

- Recording filenames mangled negative UTC offsets, so every US-timezone user
  got names like `20260727T1215000400-155_1075.wav`. They now match the
  documented `YYYYMMDD-HHMMSS-<freq>.wav`.
- The hallucination filter discarded legitimate traffic: "subscriber", routine
  trunked-radio jargon, matched the "subscribe" phrase. Matching is now on word
  boundaries.
- Retention cleanup logged spurious "Failed to remove" warnings for files it had
  already deleted.
- Timestamps used a fixed UTC offset, which was wrong on either side of a DST
  transition; they now use `zoneinfo`.
- Frequency tuning truncated instead of rounding, tuning some frequencies 1 Hz
  low.
- The hallucination filter missed punctuated forms such as "You.".
- A gain of "Auto" with different capitalisation or spacing passed validation
  but reached `rtl_fm` as a manual gain of 0 dB.
- The startup dongle check logged "passed" whatever `rtl_test` reported.

### Added

- Optional `mqtt_tls` with an optional CA path.
- A retained availability topic plus a last will, so Home Assistant marks
  entities unavailable instead of showing stale transcripts forever.
- Startup validation of the Wyoming URL, frequency range, gain, bandpass
  ordering and duration bounds, failing with a message naming the option. A
  scheme-less `host:port` is now accepted; previously it silently fell back to
  localhost.
- An AppArmor profile, pinned dependencies and pinned base images.
- `DOCS.md`, `translations/en.yaml` for the options UI, and CI running lint,
  tests and an add-on image build per supported architecture.

### Changed

- The single 1870-line `transcriber.py` is now the `rtl_fm_transcriber` package,
  twelve modules with one concern each. `transcriber.py` remains as an
  entry-point shim. Segmentation is a pure function covered by 144 tests.
- Roughly 300 lines of never-called code removed.
- `ppm` accepts negative values, which cheap dongles commonly need.
- The broker password no longer renders in clear text in the configuration UI.
- Base images updated to Alpine 3.24, which moves the runtime from Python 3.12
  to 3.14. CI tests on the same version.

## 1.4.0

- Added IANA timezone support (`timezone` env var) for localized timestamps in transcriptions and recordings
- Added streaming segmentation options for finer-grained transmission control:
  - `silence_timeout`: Time to wait for silence before ending transmission (default: 2.0s)
  - `vad_warmup_ms`: VAD warmup period in milliseconds (default: 150ms)
  - `min_transmission_duration`: Minimum duration to consider a transmission valid (default: 0.3s)
  - `max_transmission_duration`: Maximum transmission duration limit (default: 120.0s)
  - `vad_recovery_seconds`: Recovery time after voice activity ends (default: 1.0s)
- Added Wyoming protocol connection settings for tuning stability:
  - `wyoming_connection_timeout`: Connection timeout in seconds (default: 10.0s)
  - `wyoming_read_timeout`: Read timeout in seconds (default: 30.0s)
  - `wyoming_reconnect_max_attempts`: Maximum reconnection attempts (default: 3)
  - `wyoming_reconnect_delay`: Base reconnection delay in seconds (default: 1.0s)
- Added optional local audio recording feature:
  - `audio_recording`: Enable/disable audio recording (default: false)
  - `audio_retention_days`: Number of days to retain recordings (default: 7)
  - `audio_max_files`: Maximum number of recordings to keep, 0 for unlimited (default: 0)

## 1.3.0

- **Critical fix**: Changed rtl_fm sample rate from 48000 Hz to 12000 Hz for narrowband FM (public safety radio)
- Added `-E dc` to rtl_fm command for DC offset removal (reduces low-frequency hum)
- Added PPM correction support (`ppm` option) for RTL-SDR dongle clock drift calibration
- Added optional voice bandpass filter (300-3000 Hz default) to improve transcription quality
  - `bandpass_filter`: Enable/disable the filter (default: true)
  - `bandpass_low`: Low cutoff frequency in Hz (default: 300)
  - `bandpass_high`: High cutoff frequency in Hz (default: 3000)
- Fixed squelch schema range from int(0,1000) to int(0,200) (correct rtl_fm range)
- Improved VAD RMS parsing reliability using regex for cross-version sox compatibility
- Added `ppm`, `bandpass_filter`, `bandpass_low`, `bandpass_high` to default configuration

## 1.2.2

- Added `debug_audio` option. If enabled, saves `rtl_last_capture.wav` to `/config/www/` for debugging signal quality.

## 1.2.1

- Added Home Assistant **Auto-Discovery**: Sensor will appear automatically in HA (no YAML needed!)
- Inspired by `rtl_433` project best practices

## 1.2.0

- Added `-E pad` to `rtl_fm`: forces output of silence (zeros) when squelched
- This fixes pipeline crashes/timeouts by ensuring a constant data stream
- Combined with persistent pipeline, this provides stable, low-CPU operation

## 1.1.9

- Added detailed debug logging for `rtl_fm` crashes (captures stderr output)
- Fixed potential EOF handling in pipeline

## 1.1.8

- Major rewrite of capture logic to use Persistent Subprocess Pipeline
- **Fixed High CPU**: processes now cycle only once, not every 15s
- **Fixed Squelch handling**: Uses proper buffering to detect end-of-transmission rather than crude timeouts
- Improved `squelch` support (try ~100-200)

## 1.1.7

- Fixed critical bug: `NameError: capture_rate` (regression in 1.1.6)

## 1.1.6

- Architect change: Reverted to `rtl_fm` hardware squelch for low CPU usage
- Implemented "Partial Chunk" handling: if squelch is active and chunk times out, we accept whatever partial audio was captured (silence/blips) rather than crashing
- `squelch` option is now the standard rtl_fm squelch level again (try ~50-150)
- `vad_threshold` still applies to verify the captured partial audio contains voice

## 1.1.5

- Major Squelch Change: Switched from `rtl_fm` squelch (which pauses stream/causes timeouts) to `sox` noise gate
- The `squelch` option now sets the dB threshold for the software noise gate (0-1000 scale maps to -50dB to 0dB)
- This should fix timeouts and high RMS noise floor issues
- Try `squelch: 200` to start (approx -40dB)

## 1.1.4

- Increased audio capture timeout buffer (from 5s to 10s) to prevent errors with longer chunk durations

## 1.1.3

- Added `gain` configuration option (default: `auto`)
- Increased max squelch limit in config schema to 1000
- Lowered default `vad_threshold` to 0.01 (IMPORTANT: You must tune `squelch` until noise RMS is near 0)

## 1.1.2

- Added `vad_threshold` configuration option (default: 0.2)
- Expose VAD tuning to handle varying noise floors

## 1.1.1

- Enabled INFO logging for Audio RMS levels to help tune VAD threshold

## 1.1.0

- Cleaned up default configuration (removed unused HTTP path from `whisper_url`)
- Documentation updates to reflect Wyoming protocol usage

## 1.0.9

- Improved Voice Activity Detection (VAD) sensitivity (RMS threshold 0.01 -> 0.02)
- Added filter for common Whisper hallucinations ("Thank you for watching", etc.)
- Added debug logging for audio levels

## 1.0.8

- Fixed `AudioChunk` argument error (wyoming protocol)

## 1.0.7

- User requested change: Switched from HTTP API to Wyoming protocol (TCP)
- Updated `transcriber.py` to use `wyoming` python library
- Changed audio sampling to 16kHz (standard for Whisper/Wyoming)
- `whisper_url` setting is now parsed for host/port (e.g. `http://10.0.0.1:10300` -> `10.0.0.1:10300`)

## 1.0.6

- Added detailed Whisper API logging for debugging connection issues

## 1.0.5

- Fixed MQTT deprecation warning by updating to callback API version 2

## 1.0.4

- Fixed config.yaml - replaced invalid `privileged`/`full_access` options with `usb: true` and `udev: true`
- This should fix the add-on not appearing in the store

## 1.0.3

- Added `privileged: true` and `full_access: true` for RTL-SDR USB access (invalid options)
- Updated base images to Alpine 3.21

## 1.0.2

- Disabled s6-overlay init system (`init: false`) to fix startup error
- Simplified Dockerfile and run script

## 1.0.1

- Fixed s6-overlay compatibility for Home Assistant base images
- Run script now placed in `/etc/services.d/` for proper process supervision
- Uses `with-contenv bashio` for HA environment integration

## 1.0.0

- Initial release
- FM radio capture via RTL-SDR
- Whisper API transcription
- MQTT publishing
- Voice activity detection
