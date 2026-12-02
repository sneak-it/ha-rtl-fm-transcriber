# RTL-FM Transcriber

Configuration reference and usage for the RTL-FM Transcriber add-on.

## Requirements

Home Assistant 2023.11 or newer, an RTL-SDR dongle, an MQTT broker (the
Mosquitto app or any other; set `mqtt_host` and its credentials), and a Wyoming
speech-to-text service such as the Whisper app. The version floor comes from the
`homeassistant_config` folder mapping, which replaced the deprecated `config`
mapping in Supervisor 2023.11.

## Permissions

- **USB (`usb`)**: the dongle is opened through libusb, and its
  `/dev/bus/usb` path changes whenever it is replugged, so access is granted to
  USB devices rather than to one fixed path.
- **udev (`udev`)**: the host's udev database is mounted read-only, so libusb
  can identify the dongle.
- **Media folder (read-write)**: recordings, when `audio_recording` is on.
- **Home Assistant configuration folder (read-write)**: written only when
  `audio_public_www` is on, into its `www/radio-audio/` folder. The Supervisor
  has no narrower mapping for `www`.

## Configuration

| Option | Description | Default |
|--------|-------------|---------|
| `frequency` | FM frequency in MHz (e.g. 155.1075) | 155.1075 |
| `squelch` | Carrier detection threshold (1-200, higher = more selective). This is the sensitivity knob for transmission detection. | 50 |
| `noise_squelch` | dB of quieting below idle-channel hiss that audio needs to count as a transmission (0-30, 0 = off). Try 5 if recordings fill with static; see below. | 0 |
| `whisper_url` | Wyoming server URL (e.g. `tcp://host:10300`) | tcp://homeassistant.local:10300 |
| `mqtt_host` | MQTT broker hostname | core-mosquitto |
| `mqtt_port` | MQTT broker port | 1883 |
| `mqtt_topic` | Topic for transcriptions | radio/transcription |
| `mqtt_username` | MQTT username (optional) | |
| `mqtt_password` | MQTT password (optional) | |
| `gain` | RTL-SDR gain (number or "auto") | auto |
| `ppm` | PPM correction for RTL-SDR clock drift (-500 to 500) | 0 |
| `bandpass_filter` | Enable voice bandpass filter (300-3000 Hz) | true |
| `bandpass_low` | Bandpass filter low cutoff in Hz | 300 |
| `bandpass_high` | Bandpass filter high cutoff in Hz (below 6000, half the 12 kHz capture rate) | 3000 |
| `timezone` | Timezone for timestamps (IANA name) | UTC |
| `silence_timeout` | Seconds of silence that ends a transmission | 2.0 |
| `vad_warmup_ms` | Milliseconds to buffer before streaming (AGC stabilization) | 150 |
| `min_transmission_duration` | Minimum voiced audio to transcribe (seconds); shorter transmissions are discarded | 0.3 |
| `max_transmission_duration` | Maximum transmission length safety cap (seconds) | 120.0 |
| `audio_recording` | Enable audio recording for successful transcriptions | false |
| `audio_public_www` | Write recordings to the unauthenticated `/local/` path instead of `/media` (see warning below) | false |
| `mqtt_tls` | Connect to the broker over TLS | false |
| `mqtt_tls_ca` | Path to a CA certificate for `mqtt_tls` (blank = system trust store) | |
| `audio_retention_days` | Days to keep audio recordings | 7 |
| `audio_max_files` | Maximum number of audio files (0 = unlimited) | 0 |

### Audio Recording

When `audio_recording` is enabled, WAV audio files are saved for every successful transcription. Files go to `/media/radio-audio/`, which Home Assistant serves only through its authenticated endpoints, and which is what the `media-source://` URI in the MQTT payload resolves to.

**`audio_public_www` (default `false`):** setting this to `true` writes recordings to the `www/radio-audio/` folder inside your Home Assistant configuration directory instead (the same folder you would reach as `/config/www/radio-audio/` from the Home Assistant side; the add-on sees it at `/homeassistant/www/radio-audio/`). Home Assistant serves it at `/local/` with **no authentication**. Anyone who can reach your Home Assistant instance can then list and download recorded traffic. The only reason to enable it is that `/local/` URLs work in a plain HTML5 `<audio>` tag inside a markdown card; `/media` playback needs the media browser or a media player card.

**Audio files are named using the format:** `YYYYMMDD-HHMMSS-XXXX.XX.wav` (16kHz, 16-bit, mono PCM).

**Playback in Lovelace:** with the default (`/media`), use the `media_player.play_media` action or the Media browser with the `audio_url` value from the payload. With `audio_public_www: true`, `audio_url` is a `/local/...` path that an HTML5 `<audio>` element can play inline; see `home-assistant/lovelace-radio-transcriptions.yaml`.

**Retention policy:** Old recordings are automatically cleaned up based on `audio_retention_days` and `audio_max_files` settings.

### MQTT Output with Audio

When audio recording is enabled, the MQTT payload includes additional fields:
```json
{
  "text": "Unit 42 responding to Main Street",
  "frequency": "155.1075",
  "timestamp": "2026-01-25T18:15:00+00:00",
  "audio_file": "radio-audio/20260125-181500-155_1075.wav",
  "audio_url": "media-source://media_source/local/radio-audio/20260125-181500-155_1075.wav"
}
```

### rtl_fm Parameters Explained

- **squelch**: Controls the noise threshold. Higher values require stronger signals to open the squelch. For public safety monitoring, start at 50 and adjust based on your environment (range 1-200). 0 would turn the squelch off, which the add-on rejects because the squelch is what detects a transmission.
- **gain**: Use manual gain values for best results. Run `rtl_test` to find optimal gain for your dongle. Set to "auto" for automatic gain control.
- **ppm**: RTL-SDR dongles have slight clock drift. Run `rtl_test -p` to measure your dongle's PPM offset and enter it here for accurate frequency tuning.
- **bandpass_filter**: Removes low-frequency hum (below 300 Hz) and high-frequency static (above 3000 Hz) to improve transcription quality. This is recommended for emergency services monitoring.

### Voice Activity Detection (VAD) and Streaming Transcription

Detection is squelch-gated. `rtl_fm` runs with `-l <squelch> -t <blocks>`, so
while the squelch is closed it writes zeros, and when a carrier opens it writes
real audio. A chunk counts as voice when it carries real audio rather than
zeros, which means `squelch` is the sensitivity knob: raise it to ignore weak
signals and noise, lower it to catch weaker transmissions.

`squelch` measures signal power, so the level that shuts out an idle channel
moves with `gain` and the antenna. When it is set too low it opens on noise,
and an idle FM channel demodulates to loud hiss. `noise_squelch` catches that,
the way a scanner's noise squelch does: a carrier quiets the hiss above the
voice band, so audio only counts as a transmission when that hiss is at least
`noise_squelch` dB below the idle level.

It is off (0) by default, so detection is unchanged unless you turn it on. If
recordings fill with static or keep hitting `max_transmission_duration`, set it
to 5: on a real channel idle hiss stayed within 4 dB of the idle level and calls
sat 6 to 20 dB below it. Lower it if weak transmissions come out cut up.

- The idle level comes from the FM demodulator, not the dongle, so `gain` and
  the RTL-SDR model do not move it. In simulation it blocked all idle static
  whenever `squelch` was 30 or higher; below that, on a very quiet dongle, some
  static can still get through, as it would with `noise_squelch` off.
- It is measured through the bandpass filter, so it is switched off (with a log
  warning) while `bandpass_filter` is off. Moving `bandpass_high` between 2500
  and 3400 shifts it by up to 3 dB; after other changes to `bandpass_low` or
  `bandpass_high`, check that calls still come through whole.

`rtl_fm` decides the squelch once per block of about 130 ms, so that is the
resolution of every timing option below.

Audio is streamed to the Wyoming server as it arrives, so there are no hard cuts
mid-message.

**Transmission state machine:**
1. **IDLE** - squelch closed, monitoring
2. **WARMUP** - carrier opened, buffering `vad_warmup_ms` before the session opens
3. **STREAMING** - actively streaming audio to Wyoming
4. **WAITING_FOR_END** - audio stopped, silence timer running; returns to
   STREAMING if audio resumes before `silence_timeout`

A transmission ends when `silence_timeout` elapses with no audio, or when it hits
the `max_transmission_duration` cap. A carrier that stays open past the cap is
split into consecutive transmissions rather than being truncated.

**Recommended settings:**
```yaml
squelch: 50
noise_squelch: 0  # 5 if recordings fill with static
silence_timeout: 2.0
vad_warmup_ms: 150
min_transmission_duration: 0.3
max_transmission_duration: 120.0
```

With these settings:
- Squelch 50 is a starting point. The level that gates out noise depends on
  gain and antenna. If recordings run to `max_transmission_duration` with
  static around the speech, the squelch is opening on noise: set
  `noise_squelch` to 5, or raise `squelch`. If transmissions are missed,
  `squelch` is too high
- 150ms warmup buffer is captured before the Wyoming session opens, so the start
  of the transmission is not lost
- 2.0s of silence ends a transmission
- Minimum 0.3s of voiced audio filters out clicks and spurs before they reach
  the speech-to-text server
- Maximum 120s safety cap prevents a stuck carrier from streaming forever

### Wyoming Server Connection

The add-on connects to the Wyoming server (faster-whisper) for real-time streaming transcription. Connection management includes:

- **Connection timeout** — Connection attempts timeout after `wyoming_connection_timeout` seconds (default: 10s)
- **Reconnection with exponential backoff** — If Wyoming is unavailable, reconnection attempts use 1s, 2s, 4s delays (max 3 attempts)
- **Error classification** — Distinguishes between "connection refused" (server down), "connection timeout" (network issue), and "connection reset" (mid-stream disconnect)
- **Graceful degradation** — If Wyoming is unavailable, the RTL-SDR pipeline continues running; transmissions are skipped until the server recovers

**Recommended settings:**
```yaml
wyoming_connection_timeout: 10.0
wyoming_read_timeout: 30.0
wyoming_reconnect_max_attempts: 3
wyoming_reconnect_delay: 1.0
```

| Option | Default | Description |
|--------|---------|-------------|
| `wyoming_connection_timeout` | 10.0 | Seconds to wait for Wyoming connection |
| `wyoming_read_timeout` | 30.0 | Seconds to wait for transcript after AudioStop |
| `wyoming_reconnect_max_attempts` | 3 | Max reconnection attempts per transmission |
| `wyoming_reconnect_delay` | 1.0 | Initial delay between reconnection attempts (seconds) |

## MQTT Output

Published to `radio/transcription`:
```json
{
  "text": "Unit 42 responding to Main Street",
  "frequency": "155.1075",
  "timestamp": "2026-01-25T18:15:00+00:00"
}
```

`timestamp` is when the transmission began, in the configured timezone.

## Home Assistant Sensor

Add to `configuration.yaml`:
```yaml
mqtt:
  sensor:
    - name: "Radio Transcription"
      state_topic: "radio/transcription"
      value_template: "{{ value_json.text[:255] }}"
      json_attributes_topic: "radio/transcription"
```

## Example Automation

```yaml
automation:
  - alias: "Radio Keyword Alert"
    trigger:
      - platform: mqtt
        topic: radio/transcription
    condition:
      - condition: template
        value_template: "{{ 'fire' in trigger.payload_json.text|lower }}"
    action:
      - service: notify.mobile_app
        data:
          title: "🚒 Radio Alert"
          message: "{{ trigger.payload_json.text }}"
```

## Support

Report bugs and ask questions in
[GitHub issues](https://github.com/sneak-it/ha-rtl-fm-transcriber/issues).

## License

[AGPL-3.0](https://github.com/sneak-it/ha-rtl-fm-transcriber/blob/main/LICENSE)
