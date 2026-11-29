#!/bin/bash
# Installe le compte github-deploy, utilisé par GitHub Actions pour lancer
# collectives-deploy (voir deployment/github-actions/README.md du dépôt).
# Relançable sans risque : chaque étape écrase la précédente à l'identique.
#
# Usage : sudo bash setup-github-deploy.sh 'ssh-ed25519 AAAA… github-actions'
set -euo pipefail

if [[ $EUID -ne 0 ]]; then
    echo "À lancer avec sudo." >&2
    exit 1
fi
PUBKEY="${1:-}"
if [[ ! "$PUBKEY" =~ ^ssh-ed25519\ [A-Za-z0-9+/=]+(\ [A-Za-z0-9._@-]+)?$ ]]; then
    echo "Usage : sudo bash $0 'ssh-ed25519 AAAA… github-actions'" >&2
    exit 2
fi

HERE="$(cd "$(dirname "$0")" && pwd)"
ACCOUNT=github-deploy
ACCOUNT_HOME=/var/lib/github-deploy
SUDOERS=/etc/sudoers.d/github-deploy

echo "1/4 Commande forcée : /usr/local/bin/collectives-deploy-ssh"
install -m 755 -o root -g root "$HERE/collectives-deploy-ssh" /usr/local/bin/collectives-deploy-ssh

echo "2/4 Compte $ACCOUNT"
if ! id "$ACCOUNT" >/dev/null 2>&1; then
    adduser --system --group --shell /bin/bash --home "$ACCOUNT_HOME" "$ACCOUNT"
fi

echo "3/4 Règle sudo : $SUDOERS"
RULE="$ACCOUNT ALL=(root) NOPASSWD: /usr/local/sbin/collectives-deploy"
TMP_RULE="$(mktemp)"
echo "$RULE" >"$TMP_RULE"
if ! visudo -cqf "$TMP_RULE"; then
    echo "ÉCHEC : règle sudo invalide, rien n'a été installé." >&2
    exit 1
fi
install -m 440 -o root -g root "$TMP_RULE" "$SUDOERS"
rm -f -- "$TMP_RULE"
if ! visudo -cq; then
    echo "ÉCHEC : la configuration sudo complète est invalide, retrait de $SUDOERS." >&2
    rm -f -- "$SUDOERS"
    exit 1
fi

echo "4/4 Clé SSH : $ACCOUNT_HOME/.ssh/authorized_keys"
install -d -m 755 -o root -g root "$ACCOUNT_HOME/.ssh"
printf 'restrict,command="/usr/local/bin/collectives-deploy-ssh" %s\n' "$PUBKEY" \
    >"$ACCOUNT_HOME/.ssh/authorized_keys"
chown root:root "$ACCOUNT_HOME/.ssh/authorized_keys"
chmod 644 "$ACCOUNT_HOME/.ssh/authorized_keys"

echo "OK : $ACCOUNT installé."
