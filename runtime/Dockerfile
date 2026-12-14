FROM python:3.12-slim-bookworm AS game
ARG TARGETARCH
COPY terraria-server.zip game_release.py install-game.py /tmp/
RUN python /tmp/install-game.py

FROM debian:bookworm-slim
LABEL org.opencontainers.image.source="https://github.com/Bacon0033/homepute-terraria-unit"
RUN apt-get update && apt-get install -y --no-install-recommends python3 mono-runtime libmono-system-windows-forms4.0-cil libmono-system-runtime-serialization4.0-cil libmono-sqlite4.0-cil ca-certificates && rm -rf /var/lib/apt/lists/* \
    && useradd --uid 10001 --create-home terraria && install -d -o terraria -g terraria /config
COPY --from=game /vanilla /vanilla
COPY terraria_bridge.py game_release.py world_settings.py prepare_config_change.py /opt/homepute/
WORKDIR /vanilla
EXPOSE 7777/tcp 8080/tcp
HEALTHCHECK --interval=30s --timeout=12s --start-period=5m --retries=3 CMD ["/bin/bash", "-c", "exec 3<>\"/dev/tcp/127.0.0.1/${HOMEPUTE_CHANNEL_PORT:-8080}\" && printf \"GET /health HTTP/1.0\\r\\nHost: localhost\\r\\n\\r\\n\" >&3 && read -r protocol status rest <&3 && [ \"$status\" = 200 ]"]
ENTRYPOINT ["python3", "-u", "/opt/homepute/terraria_bridge.py"]
