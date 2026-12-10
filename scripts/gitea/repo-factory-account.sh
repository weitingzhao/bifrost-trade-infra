#!/usr/bin/env bash
# The command of one owner-exec card (agent-config/OWNER_EXEC.md): the Gitea account of the
# repository factory and its token, in Secret cicd/gitea-repo-factory. The executor holds no
# checkout, so the card carries this file's text whole. Run again it changes nothing that is there.
#
# The account bifrost-repo-factory is not an administrator. Its team may create repositories in the
# organisation (Gitea makes a creator the administrator of that repository, and of no other) and
# write bifrost-trade-infra, whose main refuses it. Making the team needs an administrator: a
# temporary one, made here with a random password and deleted when the script ends, however it ends
# (the Owner's own credentials are not read). Nothing prints a password or the token.
#
# Undo: delete the Secret, then the account (gitea admin user delete --username bifrost-repo-factory).
set -euo pipefail
{ set +x; } 2>/dev/null
USER_NAME=bifrost-repo-factory
in_gitea() { kubectl -n cicd exec -i deploy/gitea -c gitea -- su-exec git "$@"; }
if kubectl -n cicd get secret gitea-repo-factory -o name > /dev/null 2>&1; then
  echo "Secret cicd/gitea-repo-factory is there; nothing to do"; exit 0
fi
if ! in_gitea gitea admin user list 2>/dev/null | awk '{print $2}' | grep -qx "$USER_NAME"; then
  in_gitea gitea admin user create --username "$USER_NAME" --email "$USER_NAME@bifrost.lan" \
    --random-password --must-change-password=false > /dev/null 2>&1
  echo "account created"
fi
SETUP=repo-factory-setup
drop_setup() { in_gitea gitea admin user delete --username "$SETUP" > /dev/null 2>&1 || true; }
trap drop_setup EXIT
drop_setup
# --random-password and not --password: an exec's arguments are in the API server's audit log.
password="$(in_gitea gitea admin user create --admin --username "$SETUP" --email "$SETUP@bifrost.lan" \
  --random-password --must-change-password=false 2>/dev/null | sed -n "s/^generated random password is '\(.*\)'.*/\1/p")"
[ -n "$password" ] || { echo "FAIL: no temporary administrator"; exit 1; }
basic="$(printf '%s:%s' "$SETUP" "$password" | base64 | tr -d '\n')"; unset password
# curl reads the credential from its config on stdin; -w prints the status alone.
api() { # method path [json]
  printf 'header = "Authorization: Basic %s"\nheader = "Content-Type: application/json"\n' "$basic" |
    in_gitea curl -sS -K - -X "$1" ${3:+--data "$3"} -w '\n%{http_code}' "http://localhost:3000/api/v1$2"
}
good() { case "${1##*$'\n'}" in 2??) ;; *) echo "FAIL: $2 answered ${1##*$'\n'}"; exit 1 ;; esac; }
teams="$(api GET '/orgs/bifrost/teams?limit=50')"; good "$teams" "reading the teams"
team="$(sed '$d' <<< "$teams" | python3 -c 'import json,sys; print(next((t["id"] for t in json.load(sys.stdin) if t["name"] == "repo-factory"), ""))')"
if [ -z "$team" ]; then
  made="$(api POST /orgs/bifrost/teams '{"name":"repo-factory","description":"makes repositories (scripts/cicd/repo_factory.py)","permission":"write","can_create_org_repo":true,"includes_all_repositories":false,"units_map":{"repo.code":"write","repo.pulls":"write"}}')"
  good "$made" "making the team"
  team="$(sed '$d' <<< "$made" | python3 -c 'import json,sys; print(json.load(sys.stdin)["id"])')"
fi
[ -n "$team" ] || { echo "FAIL: no team id"; exit 1; }
good "$(api PUT "/teams/$team/members/$USER_NAME")" "adding the member"
good "$(api PUT "/teams/$team/repos/bifrost/bifrost-trade-infra")" "adding infra"
unset basic
drop_setup
token="$(in_gitea gitea admin user generate-access-token --username "$USER_NAME" \
  --token-name "repo-factory-$(date +%Y%m%d%H%M%S)" --scopes write:repository,write:organization --raw 2>/dev/null | tail -1 | tr -d '[:space:]')"
[ "${#token}" -eq 40 ] || { echo "FAIL: no token made"; exit 1; }
kubectl apply -f - > /dev/null <<MANIFEST
apiVersion: v1
kind: Secret
metadata: {name: gitea-repo-factory, namespace: cicd}
type: kubernetes.io/basic-auth
stringData: {username: $USER_NAME, password: "$token"}
MANIFEST
unset token
left="$(in_gitea gitea admin user list 2>/dev/null | grep -cw "$SETUP" || true)"
[ "$left" = 0 ] || { echo "FAIL: the temporary administrator $SETUP is still there; delete it"; exit 1; }
echo "OK: account $USER_NAME, team repo-factory ($team), Secret cicd/gitea-repo-factory"
