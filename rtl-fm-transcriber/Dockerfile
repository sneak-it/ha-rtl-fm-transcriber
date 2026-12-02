# Multi-arch base: Docker picks the architecture being built. Bump the Python
# version in .github/workflows/ci.yml along with the Alpine version here.
ARG BUILD_FROM=ghcr.io/home-assistant/base:3.24
FROM ${BUILD_FROM}

# Install RTL-SDR, audio tools, Python, and timezone data
RUN apk add --no-cache \
    rtl-sdr \
    sox \
    python3 \
    py3-pip \
    tzdata

WORKDIR /app

COPY requirements.txt /app/requirements.txt
RUN pip3 install --no-cache-dir --break-system-packages -r /app/requirements.txt

COPY rtl_fm_transcriber/ /app/rtl_fm_transcriber/
COPY run.sh /run.sh

RUN chmod a+x /run.sh

CMD [ "/run.sh" ]
