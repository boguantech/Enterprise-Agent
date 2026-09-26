#!/bin/sh
# Bootstrap the edge certificate.
#
# Two modes, chosen by what is mounted at /etc/nginx/certs:
#
#   * Real deployment: put the ACME-issued pair there as `fullchain.pem` and
#     `privkey.pem` (the http-01 challenge directory is served from
#     /var/www/certbot on port 80) and this script leaves them alone.
#
#   * No certificate yet: generate a self-signed pair so the edge always starts.
#     A deployment must never be blocked on a certificate that has not been
#     issued yet — that was the failure mode of the previous configuration, whose
#     `ssl_certificate` pointed at `/etc/letsencrypt/live/$host/fullchain.pem`,
#     a path that cannot exist before the first successful issuance, so nginx
#     refused to start and the origin was unreachable with no way to serve the
#     ACME challenge that would have fixed it.
#
# Set EDGE_SELF_SIGNED_HOST to the name clients will use; the default covers
# localhost verification.
set -eu

CERT_DIR=/etc/nginx/certs
HOST="${EDGE_SELF_SIGNED_HOST:-localhost}"

mkdir -p "$CERT_DIR"

if [ -s "$CERT_DIR/fullchain.pem" ] && [ -s "$CERT_DIR/privkey.pem" ]; then
  echo "edge: using the existing certificate in $CERT_DIR"
  exit 0
fi

echo "edge: no certificate found, generating a self-signed pair for $HOST"
openssl req -x509 -nodes -newkey rsa:2048 -days 365 \
  -keyout "$CERT_DIR/privkey.pem" \
  -out "$CERT_DIR/fullchain.pem" \
  -subj "/CN=$HOST" \
  -addext "subjectAltName=DNS:$HOST,DNS:localhost,IP:127.0.0.1"

chmod 600 "$CERT_DIR/privkey.pem"
echo "edge: self-signed certificate written to $CERT_DIR"
