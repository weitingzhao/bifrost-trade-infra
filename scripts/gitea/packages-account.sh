#!/usr/bin/env bash
# The command of one owner-exec card (agent-config/OWNER_EXEC.md): the Gitea account that holds the
# packages repositories publish, and its token, in Secret cicd/gitea-packages. The executor holds
# no checkout, so the card carries this file's text whole. Run again it changes nothing that is there.
#
# The account bifrost-packages is not an administrator and belongs to no organisation; the token
# writes packages and reads no repository. Its profile is public, so its packages are read without
# a password by whoever reaches Gitea. Nothing prints the token.
#
# Undo: delete the Secret, then the account (gitea admin user delete --purge --username
# bifrost-packages), which deletes the packages too.
set -euo pipefail
{ set +x; } 2>/dev/null
USER_NAME=bifrost-packages
in_gitea() { kubectl -n cicd exec -i deploy/gitea -c gitea -- su-exec git "$@"; }
if kubectl -n cicd get secret gitea-packages -o name > /dev/null 2>&1; then
  echo "Secret cicd/gitea-packages is there; nothing to do"; exit 0
fi
if ! in_gitea gitea admin user list 2>/dev/null | awk '{print $2}' | grep -qx "$USER_NAME"; then
  in_gitea gitea admin user create --username "$USER_NAME" --email "$USER_NAME@bifrost.lan" \
    --random-password --must-change-password=false > /dev/null 2>&1
  echo "account created"
fi
token="$(in_gitea gitea admin user generate-access-token --username "$USER_NAME" \
  --token-name "packages-$(date +%Y%m%d%H%M%S)" --scopes write:package 2>/dev/null | grep -oE '[0-9a-f]{40}' || true)"
[ "${#token}" -eq 40 ] || { echo "FAIL: no token made"; exit 1; }
kubectl apply -f - > /dev/null <<MANIFEST
apiVersion: v1
kind: Secret
metadata: {name: gitea-packages, namespace: cicd}
type: kubernetes.io/basic-auth
stringData: {username: $USER_NAME, password: "$token"}
MANIFEST
unset token
echo "OK: account $USER_NAME, Secret cicd/gitea-packages"
