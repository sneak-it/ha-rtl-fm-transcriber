"""Option loading, validation, and the config.yaml/code contract."""

import pathlib

import pytest
import yaml

from rtl_fm_transcriber.config import (
    DEFAULT_WYOMING_PORT,
    ConfigError,
    load_config,
    parse_wyoming_url,
    validate_config,
)
from rtl_fm_transcriber.recording import audio_url

ADDON = pathlib.Path(__file__).resolve().parent.parent / "rtl-fm-transcriber"
MANIFEST = yaml.safe_load((ADDON / "config.yaml").read_text())


@pytest.mark.parametrize(
    ("url", "expected"),
    [
        ("tcp://host:10300", ("host", 10300)),
        ("http://host:10300", ("host", 10300)),
        ("tcp://host", ("host", DEFAULT_WYOMING_PORT)),
        # Scheme-less forms
        ("10.0.0.1:10300", ("10.0.0.1", 10300)),
        ("myhost", ("myhost", DEFAULT_WYOMING_PORT)),
        ("  10.0.0.1:9000  ", ("10.0.0.1", 9000)),
    ],
)
def test_parse_wyoming_url(url, expected):
    assert parse_wyoming_url(url) == expected


@pytest.mark.parametrize("url", ["", "   ", None])
def test_parse_wyoming_url_rejects_empty(url):
    with pytest.raises(ConfigError):
        parse_wyoming_url(url)


def test_defaults_validate():
    validate_config(load_config())


def test_manifest_options_validate():
    validate_config(MANIFEST["options"])


def test_manifest_and_code_defaults_agree():
    """config.yaml and load_config must not drift apart."""
    assert set(load_config()) == set(MANIFEST["options"])


def test_every_option_has_a_schema_entry():
    assert set(MANIFEST["options"]) == set(MANIFEST["schema"])


def test_only_supported_arches_are_declared():
    """The base image and Home Assistant itself ship only these two."""
    assert set(MANIFEST["arch"]) == {"amd64", "aarch64"}


def test_password_uses_the_password_schema_type():
    """Otherwise the broker password renders in clear text in the UI."""
    assert MANIFEST["schema"]["mqtt_password"] == "password?"


def test_ppm_allows_negative_correction():
    """Cheap dongles commonly need a negative PPM value, e.g. -12."""
    assert MANIFEST["schema"]["ppm"] == "int(-500,500)"


def test_host_network_is_not_requested():
    """The add-on only makes outbound connections."""
    assert "host_network" not in MANIFEST


def test_media_is_mapped_for_recordings():
    assert "media:rw" in MANIFEST["map"]


@pytest.mark.parametrize(
    ("bad", "field"),
    [
        ({"frequency": 5000.0}, "frequency"),
        ({"frequency": 1.0}, "frequency"),
        ({"frequency": "155.1075"}, "frequency"),
        ({"gain": "medium"}, "gain"),
        # rtl_fm treats 0 as "squelch off", and squelch is the only voice gate.
        ({"squelch": 0}, "squelch"),
        # sox filters at the 12 kHz capture rate and exits above its Nyquist limit.
        ({"bandpass_high": 6000}, "bandpass_high"),
        ({"bandpass_low": 4000, "bandpass_high": 3000}, "bandpass_low"),
        ({"min_transmission_duration": 200.0}, "min_transmission_duration"),
    ],
)
def test_validate_rejects(bad, field):
    config = load_config() | bad
    with pytest.raises(ConfigError, match=field):
        validate_config(config)


@pytest.mark.parametrize("gain", ["auto", "AUTO", " Auto ", "", None, "28.0", "28", 28, 28.0])
def test_validate_accepts_gain_forms(gain):
    validate_config(load_config() | {"gain": gain})


def test_config_folder_is_not_mapped():
    """Its www folder is served at /local/ with no authentication, and it holds secrets.yaml."""
    assert MANIFEST["map"] == ["media:rw"]


def test_audio_url_matches_the_media_dir():
    """The advertised URI must resolve to where the file actually is.

    Regression: files were written to /config/www while audio_url advertised
    media-source://media_source/local/..., which resolves to /media, so any
    automation using audio_url got "media not found".
    """
    url = audio_url("x.wav")
    assert url == "media-source://media_source/local/radio-audio/x.wav"



def test_noise_squelch_needs_the_bandpass_filter():
    """Its idle reference is measured through the filter; without it voice reads as idle."""
    config = load_config() | {"noise_squelch": 5, "bandpass_filter": False}
    validate_config(config)
    assert config["noise_squelch"] == 0
    config = load_config() | {"noise_squelch": 5}
    validate_config(config)
    assert config["noise_squelch"] == 5
