# SecureTask — dossier technique du 25 décembre 2026

Les [commandes de préparation de la VM et les essais de livraison](#validation-finale--guide-opératoire) figurent dans la dernière partie.

## Périmètre

La branche de référence est main dans ayoubamarir27/PFA-DevSecOps. Le workflow .github/workflows/CI.yml accepte les pull requests vers main, les push sur main et les lancements manuels. Un push ne publie et ne déploie rien. Le schéma du [README](README.md) montre les dépendances.

| Étape | Entrée et décision | Preuve |
|---|---|---|
| tests | Gitleaks, contrôle des chemins Git, Bandit, pip-audit, Django | securetask-python |
| iac | Checkov 3.4.17, Ansible Core 2.22.1 et politiques Compose | securetask-iac |
| container | Image finale, Django UID 10001, Trivy, ZAP et test HTTPS | securetask-security et securetask-zap |
| sign | Trois jobs réussis et demande explicite sur main | empreinte SHA-256 de l’archive puis digest GHCR signé |
| verify | Référence GHCR par digest, identité exacte du workflow et émetteur GitHub | résumé GitHub Actions |
| deploy | Demande explicite, signature vérifiée, environnement protégé | résultats Ansible et état local de la VM |
| dashboard | Résultats des jobs et rapports disponibles, y compris après échec | dashboard/dashboard.html |

Les actions externes sont verrouillées par SHA Git complet. Les mises à jour nécessitent une revue des nouveaux commits et des versions associées. Les permissions par défaut sont vides. tests lit le dépôt et les PR. iac, container et deploy lisent le dépôt. sign seul peut écrire dans GHCR et demander un jeton OIDC. verify lit les packages. dashboard lit le dépôt et les données d’exécution. Les identifiants Git ne sont pas conservés par checkout. Les versions directes des outils Python sont fixées, sans verrouillage intégral de toutes leurs dépendances transitives.

Les rapports disponibles sont archivés 30 jours, même après échec. Gitleaks fournit un statut sans extrait de code au tableau et gère séparément son SARIF expurgé en cas de détection. Les tests de l’image produisent un JSON agrégé. Le transfert de l’image testée entre jobs utilise tested-image pendant un jour uniquement lors d’une publication demandée. Garder les artifacts privés. Le dashboard lit uniquement des compteurs et des états. Un rapport manquant apparaît indisponible. La durée GitHub va du début de la tentative jusqu’à la génération du HTML, attente d’approbation comprise. La durée finale du run reste disponible dans GitHub.

## Seuils et couverture

- Checkov examine les trois Dockerfiles et les fichiers Ansible. Un échec, un contrôle ignoré, une erreur de parsing, un framework absent, un Dockerfile non couvert ou un code outil non nul bloque la livraison. Cette politique stricte fonctionne sans abonnement aux niveaux de gravité. Checkov 3.4.17 ne propose pas ici de moteur Compose dédié. scripts/compose_policy.py contrôle les configurations résolues des services isolés, les volumes, les droits et les ports. Le Compose de développement conserve sa configuration historique.
- Trivy bloque toute CRITICAL et toute HIGH avec version corrigée. Le rapport garde les autres observations. ZAP Baseline passif bloque HIGH et MEDIUM. LOW est signalé et INFO conservé. Le code 2 n’est accepté qu’après validation du JSON et de la couverture du staging. Voir [historique](SECURITE-IMAGE.md).
- Gitleaks, Bandit, pip-audit, les tests et les sondes HTTP conservent leurs codes d’échec. Les vérifications locales de pre-commit ne remplacent pas celles du serveur.

## Démonstration contrôlée

Depuis la racine, utiliser Python 3.13, Docker Compose v2 récent et Linux ou WSL pour Ansible. Séparer les environnements des outils. Les chemins locaux des environnements ci-dessous sont ignorés par Git.

```bash
python3.13 -m venv .venv-checkov
.venv-checkov/bin/pip install checkov==3.4.17
.venv-checkov/bin/python scripts/demo.py
.venv-checkov/bin/python scripts/check_iac.py
python3.13 scripts/compose_policy.py
python3.13 -m venv .venv-ansible
.venv-ansible/bin/pip install ansible-core==2.22.1
.venv-ansible/bin/ansible-playbook -i 'release,' --syntax-check infra/deploy.yml
```

Le script demo.py remplace HTTPS par HTTP dans une copie temporaire uniquement. Le vrai contrôleur doit échouer sur CKV2_ANSIBLE_1. Le script valide ce refus puis contrôle les fichiers intacts. Examiner reports/demo/before.json et after.json. La sortie de démonstration ne sert jamais de dérogation en CI. Pour montrer un blocage GitHub à l’avenir, ouvrir une PR de démonstration isolée avec la non-conformité, constater le refus du job iac puis rétablir HTTPS dans cette même PR. Ne pas fusionner la version non conforme.

Tester ensuite le démarrage sans publication, avec données temporaires et certificat vérifié. Exécuter ces commandes dans une session Bash dédiée.

```bash
set -euo pipefail
docker build --platform linux/amd64 -f Dockerfile.final -t securetask:final .
export SECURETASK_IMAGE=securetask:final
compose=(docker compose -p securetask-smoke -f infra/compose.release.yml -f infra/smoke.override.yml)
trap '"${compose[@]}" down' EXIT
"${compose[@]}" up -d --no-build --pull never --wait --wait-timeout 90
"${compose[@]}" ps
```

Le projet temporaire n’expose aucun port et utilise deux tmpfs. La CI teste la connexion et les deux ressources statiques après le healthcheck. Le staging ZAP est un autre projet éphémère, securetask-zap. Le port de développement 8001 et la base PostgreSQL existante ne sont impliqués dans aucun de ces chemins.

## Préparation GitHub à réaliser par l’administrateur

1. Activer un ruleset pour main. Exiger une PR, une revue indépendante par les propriétaires, l’annulation des validations obsolètes, la résolution des conversations et les contrôles tests, iac, container et dashboard. Interdire les mises à jour forcées et la suppression. Restreindre les exceptions. Ne pas imposer les jobs manuels sign, verify et deploy comme prérequis des PR.
2. CODEOWNERS désigne le propriétaire déduit de l’origine Git. Vérifier ses droits et ajouter un second responsable disposant du droit d’écriture avant d’exiger une revue de propriétaire si celui-ci est également auteur. Activer la protection contre les secrets au push si disponible. Limiter les actions aux sources approuvées et aux références immuables.
3. Créer et protéger securetask-release selon le guide de validation finale ci-dessous. Seul le runner de livraison reçoit les secrets SSH et WireGuard.
4. Autoriser le dépôt à publier son package GHCR et configurer l’accès en lecture sur la VM si le package est privé. Le jeton GitHub du runner n’est pas transféré à la VM. Le journal de transparence Sigstore peut exposer des métadonnées. Un échec après le push peut laisser un digest non signé que le déploiement refusera.

Références [règles de branche GitHub](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches), [vérification Cosign](https://docs.sigstore.dev/cosign/verifying/verify/), [contrôles Checkov](https://www.checkov.io/2.Basics/Hard%20and%20soft%20fail.html).

## Déploiement persistant et récupération

Préparer une VM Linux AMD64 dédiée accessible en SSH depuis le runner avec Python compatible Ansible, Docker, Compose v2 récent, Cosign 3.1.7 et l’accès sortant à GHCR et Sigstore. Le compte dédié doit pouvoir utiliser Docker, ce qui lui confère des droits élevés. Ne pas réutiliser le poste de développement. Conserver les versions précédentes dans GHCR. Réserver le projet securetask-release et la boucle locale 127.0.0.1:18081 sur la VM.

Dans Actions, choisir SecureTask CI sur main avec vm_operation normal. publish_signed seul publie et vérifie. Pour livrer, cocher également deploy_persistent puis faire approuver l’environnement. Le job Ansible ne reçoit que la référence par digest issue du job sign. Il vérifie sur la VM la signature de l’image et de la précédente via l’identité exacte de CI.yml sur main et l’émetteur GitHub, puis contrôle RepoDigests après pull. Aucun tag mutable n’est accepté par le playbook. Les références et noms de dépôt sont à réviser lors d’un changement d’organisation. Ne pas lancer Compose persistant directement en contournant Ansible.

Les spécifications de chaque digest sont conservées sous ~/.local/share/securetask-release/ avec state.json. L’application génère une clé Django et un certificat local dans le volume release_data de ce projet, protégé par UID 10001 et umask 077. La sonde Ansible récupère uniquement le certificat public depuis le conteneur vérifié et contrôle HTTPS sur la VM sans désactiver la validation. Le certificat local de 90 jours est renouvelé au démarrage lorsqu’il reste moins d’un jour. Prévoir la rotation avant expiration. Ce TLS local ne fournit pas de domaine public.

La première installation migre une nouvelle base SQLite. Les livraisons suivantes refusent les migrations en attente. Prévoir un arrêt contrôlé, une sauvegarde chiffrée vérifiée du volume et une procédure de migration séparée si le schéma change. Ce déploiement mono-hôte peut subir une brève interruption.

En cas d’échec de santé après démarrage, le playbook tente de restaurer l’image précédente vérifiée et reteste le service, tout en signalant la livraison comme échouée. En première installation il arrête le service fautif. Une erreur SSH ou une indisponibilité Docker peut nécessiter une intervention. Le rollback manuel depuis une machine d’administration requiert un inventaire privé contenant un seul hôte nommé release, des clés hôtes vérifiées et un historique valide. Ne pas le lancer pendant une autre livraison.

```bash
.venv-ansible/bin/ansible-playbook -i "$INVENTORY" infra/deploy.yml -e operation=rollback
```

Le retour arrière ne supprime pas de volume et ne restaure pas de schéma. Après une livraison réelle, vérifier l’état du service, les trois réponses HTTPS 200, l’image dans state.json et le résumé de vérification. Pour tester la récupération, utiliser une VM de démonstration ayant déjà reçu deux versions signées compatibles.

## Mesures locales du 25 décembre 2026

La campagne locale de 1 min 45 s couvre les tests et scans sur image déjà construite ainsi que les sondes temporaires. La durée comprend l’orchestration locale. Elle ne mesure pas l’exécution distante. Le [dashboard local](reports/validation/dashboard.html) est ignoré par Git. Pour le régénérer sur ce poste, exécuter la commande suivante.

```powershell
.\.venv\Scripts\python.exe scripts/dashboard.py reports/validation
```

- Gitleaks 8.30.1 sur 10 commits sans détection. Bandit sans alerte. pip-audit sans vulnérabilité connue dans les 10 dépendances du rapport standard. Un contrôle complémentaire hors chronométrage a confirmé les 11 empreintes de wheels sous Linux puis audité les 11 distributions installées, dont packaging, sans vulnérabilité connue. Le verrou AMD64 Linux ne correspond pas aux wheels Windows. Le dashboard inclut ce résultat complémentaire. scripts/coverage_lock.py refuse un inventaire divergent.
- 13 tests Django réussis sous UID 10001. Douze tests des seuils Trivy et ZAP réussis.
- Checkov 131 contrôles Dockerfile et 3 Ansible réussis, aucun ignoré, aucune erreur de parsing. L’environnement local sans réseau n’a pas téléchargé les correspondances de documentation Prisma. Les règles embarquées ont été exécutées.
- Trivy 0 CRITICAL et 53 HIGH sans correctif indiqué. SBOM CycloneDX de 99 composants. ZAP 13 URL, 15 INFO, zéro LOW, MEDIUM ou HIGH. Code natif 2, seuil accepté. Le JSON garde aussi les diagnostics réseau globaux du scanner isolé.
- Connexion, CSS et JavaScript vérifiés en HTTPS avec HTTP 200 sur le projet temporaire. Ansible a refusé une référence par tag, un retour arrière sans historique et une cible de test sans Cosign avant tout changement.
- Aucun essai distant de publication, de signature OIDC, de déploiement signé ni de restauration d’une version antérieure. Les protections de branche et l’environnement protégé ne sont pas configurés par les fichiers du dépôt.

## Validation finale — guide opératoire

### Git et protections GitHub

Depuis PowerShell à la racine, une fois l’index relu, créer une branche de PR en gardant les fichiers déjà préparés. Ces commandes sont manuelles. Arrêter si un contrôle échoue ou si la sélection diffère des 24 fichiers attendus.

```powershell
git diff --cached --name-status
git diff --cached --check
.\.venv-hooks\Scripts\pre-commit.exe run
git switch -c validation/securetask-devsecops
git commit -m "Finalise la CI DevSecOps et prepare la livraison signee de SecureTask"
git push -u origin validation/securetask-devsecops
```

1. Dans **Settings → Actions → General**, conserver les permissions de lecture par défaut, autoriser les actions nécessaires par SHA et vérifier l’accès GHCR du dépôt. Prévoir les droits de création du package et de publication de signature. Aucun jeton de registre permanent côté runner.
2. Dans **Settings → Rules → Rulesets → New branch ruleset**, cibler la branche main, activer le ruleset, interdire suppression et force push, imposer les PR, résoudre les discussions et invalider les anciennes approbations. Exiger une revue indépendante. Le fichier CODEOWNERS désigne uniquement @ayoubamarir27. Si cette personne est l’auteur, ajouter un autre propriétaire habilité avant de rendre sa revue obligatoire. La première PR utilise le CODEOWNERS de la branche cible.
3. Ouvrir une PR de validation vers main. Dès le premier passage, sélectionner les contrôles réellement proposés par GitHub pour tests, iac, container et dashboard. Exiger une branche à jour avant fusion. Ne pas rendre obligatoires sign, verify et deploy sur les PR. Vérifier les artifacts puis fusionner par PR seulement après validation.
4. Dans **Settings → Environments → New environment**, créer **securetask-release** avant tout lancement manuel. Choisir **Selected branches and tags**, ajouter uniquement la branche main, aucun tag. Exiger un reviewer indépendant, cocher **Prevent self-review** et interdire le contournement administrateur si disponible. Si le forfait ne permet pas cette protection, ne pas confier les secrets de livraison au job avant d’avoir établi une protection équivalente. Sur GitHub Free, Pro et Team, les reviewers obligatoires d’environnement ne sont disponibles que pour les dépôts publics. Ne pas rendre le dépôt public pour contourner cette limite.
5. La protection de cet environnement concerne le job deploy. Le job sign peut déjà publier après validation de la CI lors d’une demande manuelle explicite. Limiter les droits d’écriture et de lancement du workflow. Conserver un historique des digests signés.

### Chemin réseau retenu

Le runner GitHub hébergé crée une interface WireGuard éphémère stwg. Une seule route, 10.203.77.1/32, passe dans le tunnel. Le compte SSH est securetask et l’adresse du runner dans le tunnel est 10.203.77.2. Le job exige la bonne clé hôte SSH et ne possède aucun chemin de repli vers SSH public. Les opérations de livraison partagent la même concurrence GitHub. Réserver ces adresses pour éviter tout conflit réseau.

La VM dédiée doit être joignable sur UDP 51820 par une IP publique, un nom DNS ou une redirection NAT limitée à ce port. N’ouvrir ni TCP 22, ni 8000, ni 8001, ni 18081 sur Internet, y compris en IPv6. Prévoir les sorties DNS, NTP et HTTPS vers les dépôts Ubuntu et Docker, GitHub, GHCR et Sigstore. Une VM locale derrière CGNAT sans redirection n’est pas joignable par cette configuration. Employer alors un relais VPN maîtrisé ou un runner éphémère dédié dans le réseau privé avec un workflow adapté. Ne pas utiliser un runner de PR comme machine de livraison.

### 1. Identifiants du runner, sur un poste d’administration de confiance

Depuis Ubuntu ou WSL sur le système de fichiers Linux, en dehors du dépôt. Utiliser un dossier neuf, sans journalisation de commandes sensibles. Le compte GitHub CLI doit être autorisé à gérer les secrets d’environnement. Les clés ne sont jamais affichées.

```bash
set -euo pipefail
sudo apt-get update
sudo apt-get install -y wireguard-tools openssh-client gh
umask 077
mkdir -m 700 "$HOME/securetask-keys"
cd "$HOME/securetask-keys"
wg genkey > runner.wg
wg pubkey < runner.wg > runner.wg.pub
ssh-keygen -q -t ed25519 -N '' -f runner.ssh -C securetask-release
ssh-keygen -lf runner.ssh.pub
```

Transférer seulement runner.wg.pub et runner.ssh.pub vers /root/securetask-bootstrap/ sur la VM par la console sécurisée de l’hébergeur ou son mécanisme de provisionnement. Garder les clés privées hors de la VM, dans un stockage chiffré maîtrisé. Aucune clé réelle n’est incluse dans ce dépôt.

### 2. VM Ubuntu Server 24.04 LTS AMD64 neuve

Depuis une **console hors bande** avec accès de secours testé. Avant d’installer SSH, configurer le pare-feu de l’hébergeur pour refuser par défaut tout trafic entrant, sauf UDP 51820. Ne pas exécuter ces commandes sur le poste de développement ni via une connexion SSH dont elles pourraient couper l’accès. Les commandes supposent une VM vierge et s’exécutent en root après sudo -i.

```bash
set -euo pipefail
test "$(dpkg --print-architecture)" = amd64
. /etc/os-release
test "$VERSION_CODENAME" = noble
cd /root/securetask-bootstrap
test -s runner.wg.pub
ssh-keygen -lf runner.ssh.pub
apt-get update
apt-get install -y ca-certificates curl python3 openssh-server wireguard-tools ufw jq
ufw default deny incoming
ufw default allow outgoing
ufw allow 51820/udp
ufw allow in on wg0 from 10.203.77.2 to 10.203.77.1 port 22 proto tcp
ufw --force enable
ufw status verbose

install -m 0755 -d /etc/apt/keyrings
curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
chmod a+r /etc/apt/keyrings/docker.asc
cat >/etc/apt/sources.list.d/docker.sources <<'EOF'
Types: deb
URIs: https://download.docker.com/linux/ubuntu
Suites: noble
Components: stable
Architectures: amd64
Signed-By: /etc/apt/keyrings/docker.asc
EOF
apt-get update
apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
systemctl enable --now docker
docker compose version

curl -fsSL https://github.com/sigstore/cosign/releases/download/v3.1.7/cosign-linux-amd64 -o cosign-linux-amd64
echo '51c91de4d1a42872db0067b48518175e8cb08f6c1d53c21bdc8cb1c552f53afe  cosign-linux-amd64' | sha256sum --check -
install -m 0755 cosign-linux-amd64 /usr/local/bin/cosign
cosign version

adduser --disabled-password --gecos '' securetask
usermod -aG docker securetask
install -d -m 0700 -o securetask -g securetask /home/securetask/.ssh
printf 'restrict,from="10.203.77.2" %s\n' "$(cat runner.ssh.pub)" > /home/securetask/.ssh/authorized_keys
chown securetask:securetask /home/securetask/.ssh/authorized_keys
chmod 0600 /home/securetask/.ssh/authorized_keys
cat >/etc/ssh/sshd_config.d/00-securetask.conf <<'EOF'
PermitRootLogin no
PasswordAuthentication no
KbdInteractiveAuthentication no
PubkeyAuthentication yes
AllowUsers securetask@10.203.77.2
DisableForwarding yes
EOF
install -d -m 0755 /run/sshd
sshd -t
systemctl enable --now ssh
systemctl reload ssh

umask 077
install -d -m 0700 /etc/wireguard
test ! -e /etc/wireguard/wg0.conf
wg genkey > /etc/wireguard/server.key
wg pubkey < /etc/wireguard/server.key > server.wg.pub
{
  printf '[Interface]\nAddress = 10.203.77.1/32\nListenPort = 51820\nMTU = 1380\n'
  printf 'PrivateKey = %s\n' "$(cat /etc/wireguard/server.key)"
  printf '\n[Peer]\nPublicKey = %s\nAllowedIPs = 10.203.77.2/32\n' "$(cat runner.wg.pub)"
} > /etc/wireguard/wg0.conf
chmod 0600 /etc/wireguard/wg0.conf
systemctl enable --now wg-quick@wg0
ip route get 10.203.77.2
wg show wg0 listen-port
awk '{print "10.203.77.1", $1, $2}' /etc/ssh/ssh_host_ed25519_key.pub > known_hosts
ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub
sudo -u securetask -H docker version
sudo -u securetask -H docker compose version
sudo -u securetask -H cosign version
```

Le membre du groupe docker a des droits comparables à root. Réserver la VM et la clé à ce projet. Le pare-feu du fournisseur reste indispensable, notamment pour les ports publiés par Docker. Le contrôle de clé hôte ne repose pas sur un ssh-keyscan non authentifié. Récupérer par la console serveur les seuls fichiers publics server.wg.pub et known_hosts dans le dossier d’administration. Comparer l’empreinte SSH avant de poursuivre.

Pour GHCR privé, sous le compte securetask, configurer un accès en lecture seule au package. Utiliser un compte technique autorisé et un gestionnaire d’identifiants Docker. Sans gestionnaire, Docker peut stocker le jeton en clair encodé dans son fichier de configuration. Depuis la console root, ouvrir une session avec sudo -iu securetask puis exécuter les commandes suivantes dans Bash. Ne pas enregistrer le jeton dans un script.

```bash
read -r -p 'Compte GitHub de lecture : ' GH_USER
read -rs -p 'Jeton GHCR read:packages : ' GH_PAT
printf '%s' "$GH_PAT" | docker login ghcr.io --username "$GH_USER" --password-stdin
unset GH_PAT
```

### 3. Les cinq secrets GitHub de securetask-release

Sur le poste d’administration, après création et protection de l’environnement, charger les fichiers via GitHub CLI ou employer l’interface Environment secrets. Ces commandes écrivent les secrets sur GitHub et nécessitent une décision explicite de l’administrateur. Aucune clé serveur privée ne quitte la VM.

```bash
set -euo pipefail
cd "$HOME/securetask-keys"
ssh-keygen -lf known_hosts
gh auth status >/dev/null 2>&1
repo=ayoubamarir27/PFA-DevSecOps
read -r -p 'Nom DNS ou IPv4 public de la VM, sans port : ' endpoint
printf '%s:51820' "$endpoint" | gh secret set WG_ENDPOINT --repo "$repo" --env securetask-release
gh secret set WG_PRIVATE_KEY --repo "$repo" --env securetask-release < runner.wg
gh secret set WG_SERVER_PUBLIC_KEY --repo "$repo" --env securetask-release < server.wg.pub
gh secret set DEPLOY_SSH_KEY --repo "$repo" --env securetask-release < runner.ssh
gh secret set DEPLOY_KNOWN_HOSTS --repo "$repo" --env securetask-release < known_hosts
gh secret list --repo "$repo" --env securetask-release
```

### 4. Validation manuelle après fusion sur main

Dans Actions → SecureTask CI → Run workflow, choisir main. La CI doit passer avant chaque opération. Le job deploy requiert en plus l’approbation de securetask-release.

| vm_operation | publish_signed | deploy_persistent | Effet |
|---|---|---|---|
| preflight | non | non | Test du tunnel, SSH, ping Ansible, Docker, Compose et Cosign. Aucun push GHCR ni déploiement |
| normal | non | non | CI seule |
| normal | oui | non | Publication et signature GHCR puis vérification du digest |
| normal | oui | oui | Publication, signature, vérification et livraison du digest vérifié |
| rollback | non | non | Retour à la référence précédente de la VM, après authentification des deux images |

Vérifier d’abord preflight. Une absence de handshake impose de revoir UDP, NAT, clés et routes. Un échec de clé hôte impose une vérification indépendante. Ne jamais désactiver StrictHostKeyChecking. Un preflight réussi ne valide pas l’accès au package privé. Le mode normal avec les deux cases cochées publie une nouvelle image, même après un essai de publication seule. Toujours utiliser le digest du run effectivement déployé.

Depuis la console de la VM sous securetask, après une livraison autorisée, copier uniquement la référence publique par digest du résumé verify. Ces commandes comparent le digest signé, l’état du playbook et l’ID de l’image du conteneur en cours, puis testent les trois ressources sans contourner TLS.

```bash
set -euo pipefail
cd "$HOME/.local/share/securetask-release"
read -r -p 'Image complète ghcr.io/...@sha256: du résumé verify : ' expected
[[ "$expected" =~ ^ghcr[.]io/ayoubamarir27/pfa-devsecops@sha256:[a-f0-9]{64}$ ]]
test "$(jq -er .current state.json)" = "$expected"
cosign verify "$expected" \
  --certificate-identity https://github.com/ayoubamarir27/PFA-DevSecOps/.github/workflows/CI.yml@refs/heads/main \
  --certificate-oidc-issuer https://token.actions.githubusercontent.com >/dev/null
export SECURETASK_IMAGE="$expected"
cid=$(docker compose -p securetask-release -f "${expected##*:}/compose.yml" ps -q web)
test -n "$cid"
test "$(docker inspect --format '{{.Image}}' "$cid")" = "$(docker image inspect --format '{{.Id}}' "$expected")"
test "$(docker inspect --format '{{.State.Health.Status}}' "$cid")" = healthy
docker port "$cid" 8000/tcp
for path in connexion/ static/tasks/app.js static/tasks/style.css; do
  code=$(curl --noproxy '*' --cacert tls.crt --max-time 10 --silent --show-error --output /dev/null --write-out '%{http_code}' "https://127.0.0.1:18081/$path")
  printf '%s %s\n' "$path" "$code"
  test "$code" = 200
done
jq '{current,previous}' state.json
```

Conserver les preuves de deux déploiements A puis B avec digests distincts et schémas compatibles. Avant le rollback, vérifier current=B et previous=A, conserver une sauvegarde chiffrée et s’assurer de la disponibilité des deux signatures. Lancer rollback seul puis répéter les contrôles avec le digest A. Attendre current=A, previous=B, état healthy et trois HTTP 200. Le rollback échange les références. Ne pas le répéter sans vérifier l’état. Si B échoue au démarrage, le bloc rescue tente de réactiver A et maintient le job en échec. Une première livraison n’a aucune version précédente. Aucune restauration de base ni suppression de volume n’est effectuée.

Sources de préparation [réseau WireGuard sur GitHub Actions](https://docs.github.com/en/actions/how-tos/manage-runners/github-hosted-runners/connect-to-a-private-network/connect-with-wireguard), [environnements GitHub](https://docs.github.com/en/actions/reference/workflows-and-actions/deployments-and-environments), [installation Docker Ubuntu](https://docs.docker.com/engine/install/ubuntu/), [WireGuard](https://www.wireguard.com/quickstart/), [Cosign 3.1.7](https://github.com/sigstore/cosign/releases/tag/v3.1.7).
