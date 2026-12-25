#!/usr/bin/env bash
# Run as root from /opt/callsentry on the CloudFormation host.
set -euo pipefail
umask 077
source /root/callsentry.conf
export AWS_DEFAULT_REGION
read_secret() {
  aws secretsmanager get-secret-value --secret-id "$1" --query SecretString --output text
}
uri=$(read_secret "$ATLAS_SECRET")
[[ "$uri" == mongodb+srv://* && "$uri" != *$'\n'* && "$uri" != *"'"* ]] || exit 1
jwt=$(read_secret "$APP_SECRET")
test -n "$jwt"

cat >.env.new <<CONFIG
ENV=production
AWS_DEFAULT_REGION=$AWS_DEFAULT_REGION
JWT_SECRET_KEY=$jwt
S3_BUCKET=$S3_BUCKET
MONGODB_URI='$uri'
MONGODB_DB_NAME=callsentry
SITE_ADDRESS=$SITE_ADDRESS
PUBLIC_URL=https://$SITE_ADDRESS
HTTP_PORT=80
HTTPS_PORT=443
WHISPER_MODEL=tiny
CONFIG
mv .env.new .env
