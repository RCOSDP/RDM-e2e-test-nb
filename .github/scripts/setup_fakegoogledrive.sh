#!/bin/bash
set -xeuo pipefail

SCRIPT_DIR=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
FIXTURE_DIR=$(cd "${SCRIPT_DIR}/../../docker/fakegoogledrive" && pwd)
COMMAND=${1:?Usage: setup_fakegoogledrive.sh <prepare|install|down> [RDM directory]}
FAKEGOOGLEDRIVE_URL=https://192.168.168.167:19443

case "$COMMAND" in
  prepare)
    RDM_DIR=${2:?RDM directory is required}
    mkdir -p "${FIXTURE_DIR}/.state"
    openssl req -x509 -newkey rsa:2048 -nodes -days 3 \
      -keyout "${FIXTURE_DIR}/.state/server.key" \
      -out "${FIXTURE_DIR}/.state/server.crt" \
      -subj '/CN=192.168.168.167' \
      -addext 'subjectAltName=IP:192.168.168.167' \
      -addext 'basicConstraints=critical,CA:TRUE'
    chmod 644 "${FIXTURE_DIR}/.state/server.key"
    set +x
    client_secret=$(openssl rand -hex 16)
    cat > "${FIXTURE_DIR}/.state/fakegoogledrive.env" <<ENV
FAKEGOOGLEDRIVE_CLIENT_ID=rdm-e2e
FAKEGOOGLEDRIVE_CLIENT_SECRET=${client_secret}
FAKEGOOGLEDRIVE_REDIRECT_URI=http://192.168.168.167:5000/oauth/callback/googledrive/
ENV
    cat > "${RDM_DIR}/addons/googledrive/settings/local.py" <<SETTINGS
CLIENT_ID = 'rdm-e2e'
CLIENT_SECRET = '${client_secret}'
OAUTH_BASE_URL = '${FAKEGOOGLEDRIVE_URL}/o/oauth2/'
API_BASE_URL = '${FAKEGOOGLEDRIVE_URL}/'
SETTINGS
    set -x
    cat >> "${RDM_DIR}/.docker-compose.wb.env" <<ENV

GOOGLEDRIVE_PROVIDER_CONFIG_BASE_URL=${FAKEGOOGLEDRIVE_URL}/drive/v2
GOOGLEDRIVE_PROVIDER_CONFIG_BASE_UPLOAD_URL=${FAKEGOOGLEDRIVE_URL}/upload/drive/v2
ENV
    ;;
  install)
    RDM_DIR=${2:?RDM directory is required}
    docker compose -f "${FIXTURE_DIR}/compose.yaml" up -d --build
    curl --fail --retry 20 --retry-connrefused --retry-delay 1 \
      --cacert "${FIXTURE_DIR}/.state/server.crt" "${FAKEGOOGLEDRIVE_URL}/"
    cd "$RDM_DIR"
    for service in web api worker wb wb_worker; do
      container=$(docker-compose ps -q "$service")
      docker cp "${FIXTURE_DIR}/.state/server.crt" "${container}:/tmp/fakegoogledrive-ca.crt"
      docker-compose exec -T "$service" python3 - <<'PY'
import ssl
from pathlib import Path
import certifi

certificate = Path('/tmp/fakegoogledrive-ca.crt').read_bytes()
bundle = Path(certifi.where())
if certificate not in bundle.read_bytes():
    with bundle.open('ab') as stream:
        stream.write(b'\n' + certificate)
openssl_bundle = Path(ssl.get_default_verify_paths().openssl_cafile)
openssl_bundle.write_bytes(bundle.read_bytes())
PY
    done
    docker-compose restart web api worker wb wb_worker
    ;;
  down)
    docker compose -f "${FIXTURE_DIR}/compose.yaml" down -v
    ;;
  *)
    echo "Unknown command: $COMMAND" >&2
    exit 1
    ;;
esac
