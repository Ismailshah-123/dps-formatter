#!/usr/bin/env bash
# Create a self-signed certificate for a LAN-only pilot of docker-compose.https.yml.
# Usage: scripts/make_selfsigned_cert.sh <hostname-or-ip> [cert-dir]   (default ./certs)
# Browsers warn until the certificate is trusted on each staff computer; for anything beyond a
# pilot use a real certificate (school IT, Let's Encrypt). The private key is created mode 600.
set -euo pipefail
HOST=${1:?hostname or IP required}
DIR=${2:-certs}
mkdir -p "$DIR"
if [[ "$HOST" =~ ^[0-9.]+$ ]]; then SAN="IP:$HOST"; else SAN="DNS:$HOST"; fi
openssl req -x509 -newkey rsa:3072 -sha256 -days 825 -nodes \
  -keyout "$DIR/privkey.pem" -out "$DIR/fullchain.pem" \
  -subj "/CN=$HOST" -addext "subjectAltName=$SAN,DNS:localhost,IP:127.0.0.1" 2>/dev/null
chmod 600 "$DIR/privkey.pem"; chmod 644 "$DIR/fullchain.pem"
# The TLS container runs nginx as uid 101 (nginx-unprivileged); give it the key, nobody else.
chown 101:101 "$DIR/privkey.pem" 2>/dev/null || echo "Note: run as root or chown 101:101 $DIR/privkey.pem so the TLS container can read it"
echo "Certificate for $HOST written to $DIR"
