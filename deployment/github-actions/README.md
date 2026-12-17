# Déploiement de l'instance d'Annecy depuis GitHub

Le workflow `.github/workflows/deploy_annecy.yml` se déclenche quand une release est
publiée (les pré-releases sont ignorées). Il attend qu'un relecteur de l'environnement
`production-annecy` l'approuve, puis se connecte en SSH au serveur avec une clé qui ne
peut lancer que `sudo collectives-deploy <tag>`.

Pour redéployer ou revenir en arrière : *Actions › Déploiement Annecy › Run workflow*,
puis choisir le tag dans *Use workflow from*. Ce n'est possible que pour les tags qui
contiennent ce workflow ; pour les plus anciens, passer par `ssh collectives`.

Installé en prod le 27/11/2026.

## Mise en place sur le serveur

`setup-github-deploy.sh` installe la commande forcée `collectives-deploy-ssh`, le
compte `github-deploy`, sa règle sudo (vérifiée par `visudo`) et sa clé publique avec
`restrict,command=…`. Relançable, il sert aussi à changer de clé :

```bash
ssh-keygen -t ed25519 -N '' -C github-actions -f deploy_key
scp -P 2222 setup-github-deploy.sh collectives-deploy-ssh <compte>@collectives.cafannecy.fr:
ssh -t <compte>@collectives.cafannecy.fr -p 2222 \
  sudo bash setup-github-deploy.sh "'$(cat deploy_key.pub)'"
# Test : doit répondre « Refusé », sans ouvrir de shell
ssh -i deploy_key -p 2222 github-deploy@collectives.cafannecy.fr ls
```

Le compte a un shell car sshd lance la commande forcée par ce shell ; `restrict` et
`command=` empêchent tout le reste (terminal, transfert de ports, autre commande).
Les fichiers appartiennent à root : le compte ne peut pas modifier sa propre clé.

## Mise en place sur GitHub (compte admin)

```bash
R=Club-Alpin-Annecy/collectives

# Environnement : relecteurs obligatoires, limité aux tags v*
gh api -X PUT repos/$R/environments/production-annecy --input - <<'EOF'
{"reviewers": [{"type": "User", "id": 2852204}, {"type": "User", "id": 45011516}],
 "deployment_branch_policy": {"protected_branches": false, "custom_branch_policies": true}}
EOF
gh api -X POST repos/$R/environments/production-annecy/deployment-branch-policies \
  -f name='v*' -f type=tag

# Clé privée générée plus haut, supprimée une fois envoyée ; empreinte du serveur
gh secret set DEPLOY_SSH_KEY --env production-annecy -R $R < deploy_key && shred -u deploy_key
gh variable set DEPLOY_KNOWN_HOSTS --env production-annecy -R $R \
  --body '[collectives.cafannecy.fr]:2222 ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIMoNDY9/i86U6EBsZ/REX/ti7N791hjE5Dgr0adxoEE7'

# Tags v* : seuls les admins peuvent les créer, les déplacer ou les supprimer
gh api -X POST repos/$R/rulesets --input - <<'EOF'
{"name": "Tags de release", "target": "tag", "enforcement": "active",
 "conditions": {"ref_name": {"include": ["refs/tags/v*"], "exclude": []}},
 "rules": [{"type": "creation"}, {"type": "update"}, {"type": "deletion"}],
 "bypass_actors": [{"actor_id": 5, "actor_type": "RepositoryRole", "bypass_mode": "always"}]}
EOF
```

L'empreinte du serveur est fixée dans `DEPLOY_KNOWN_HOSTS` : le workflow refuse de se
connecter si le serveur présente une autre clé.
