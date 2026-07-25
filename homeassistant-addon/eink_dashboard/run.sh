#!/usr/bin/with-contenv bashio
set -e

export HA_URL="$(bashio::config 'ha_url')"
configured_ha_token="$(bashio::config 'ha_token')"
if [ -n "$configured_ha_token" ]; then
  export HA_TOKEN="$configured_ha_token"
else
  export HA_TOKEN="$SUPERVISOR_TOKEN"
fi
export DEVICE_ID="$(bashio::config 'device_id')"
export DEVICE_TOKEN="$(bashio::config 'device_token')"
export EDITOR_TOKEN="$(bashio::config 'editor_token')"
export TIMEZONE="$(bashio::config 'timezone')"
export POLL_INTERVAL_SECONDS="$(bashio::config 'poll_interval_seconds')"
export CONFIG_PATH=/app/config/dashboard.yaml
export DATA_PATH=/data

exec uvicorn renderer.app.main:app --host 0.0.0.0 --port 8080
