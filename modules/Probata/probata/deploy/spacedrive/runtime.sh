#!/usr/bin/env bash
set -euo pipefail

read_http_auth() {
    local credentials
    credentials=$(< /run/secrets/spacedrive_auth)
    if [[ "$credentials" != ?*:?* || "$credentials" == *:*:* || "$credentials" == *,* \
        || "$credentials" == *$'\n'* || "$credentials" == *$'\r'* ]]; then
        echo "Spacedrive requires one nonempty username:password in spacedrive_auth" >&2
        return 1
    fi
    printf '%s' "$credentials"
}

case "$1" in
    daemon)
        if [[ ! -s "$DATA_DIR/spacedrive.json" || ! -s "$DATA_DIR/device.json" ]]; then
            echo "Existing Spacedrive state is required at $DATA_DIR" >&2
            exit 1
        fi
        exec /opt/spacedrive/sd-daemon --data-dir "$DATA_DIR" --no-default-sources
        ;;
    daemon-ready)
        secret=$(< "$DATA_DIR/rpc.secret")
        exec 3<>/dev/tcp/127.0.0.1/6969
        printf '{"auth":"%s"}\n{"Ping":null}\n' "$secret" >&3
        IFS= read -r -t 4 reply <&3
        [[ "$reply" == '"Pong"' ]]
        ;;
    server)
        SD_AUTH=$(read_http_auth)
        export SD_AUTH
        exec /opt/spacedrive/sd-server --require-existing-daemon
        ;;
    server-ready)
        basic=$(read_http_auth | base64 -w0)
        reply=$(printf 'header = "Authorization: Basic %s"\n' "$basic" \
            | curl --config - --silent --fail --max-time 4 --noproxy '*' \
                --header 'Content-Type: application/json' --data '{"Ping":null}' \
                "http://127.0.0.1:$PORT/rpc")
        [[ "$reply" == '"Pong"' ]]
        ;;
    *)
        echo "Expected daemon, daemon-ready, server or server-ready" >&2
        exit 2
        ;;
esac
