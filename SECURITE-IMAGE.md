# SecureTask — contrôle de l’image du 24 décembre 2026

## Choix et périmètre

Dockerfile (V1) utilise une base flottante et installe pip et les dépendances dans la même image. Dockerfile.v2 dépend du tag local V1 et retire pip dans une couche ultérieure. Les deux restent disponibles. Le compose.yml existant reste sur V1, sans redéploiement sur le port 8001. Aucun volume PostgreSQL modifié.

Dockerfile.final partage une base Python 3.13 slim figée par digest entre les étapes. Le constructeur installe uniquement des wheels vérifiés par SHA-256. Le runtime retire pip, reçoit le préfixe installé, conserve le code sous propriété root et lance Django sous 10001:10001. Le serveur de développement est réservé au local. Pour SQLite sur disque, le répertoire du projet doit être inscriptible, d’où la copie temporaire dans le staging.

requirements.linux.lock fixe les huit wheels téléchargés sous Python 3.13 Linux AMD64. Actualiser ensemble requirements.txt, les versions et empreintes du verrou lors des mises à jour. Le build utilise requirements.txt comme contraintes. Réexaminer régulièrement les digests Python, Trivy et ZAP. Les entrées sont figées, l’identité bit à bit des builds n’a pas été mesurée.

.gitignore et .dockerignore excluent reports/ du suivi et du contexte Docker. Les rapports peuvent contenir des informations techniques sensibles.

## Résultats locaux

- docker build --check sans avertissement pour les trois Dockerfiles. Image securetask:final construite, manifeste AMD64 sha256:85083aedb2906b504dfc28a23f0daa4eca22fea7078b35c723bb879495d99040.
- UID et GID 10001 vérifiés sans réseau, sans capacités et avec no-new-privileges. Django check sans problème et 10 tests réussis sur SQLite.
- Trivy 0.77.0, base actualisée, Debian 13.8 et paquets Python. Comptage des occurrences par paquet dans reports/trivy.json, sans dédoublonnage des CVE.

| Sévérité | Avec version corrigée | Sans version corrigée indiquée |
|---|---:|---:|
| CRITICAL | 0 | 0 |
| HIGH | 0 | 53 |
| MEDIUM | 0 | 74 |
| LOW | 0 | 68 |
| UNKNOWN | 0 | 19 |

Trivy a signalé les limites possibles des SBOM tierces et l’utilisation de sévérités provenant de plusieurs fournisseurs. Le scan a porté sur l’archive Docker. Le rapport JSON complet sert au contrôle et à la conversion CycloneDX. reports/sbom.cdx.json a été relu en JSON, format CycloneDX 1.7, 96 composants. Aucune validation intégrale du schéma. Utiliser le JSON Trivy pour les vulnérabilités.

Quality Gate local réussi (code 0, reports/gate.txt). Les références fournies V1 (58 HIGH) et V2 (53 HIGH) comptaient chacune zéro CRITICAL. Ces images n’ont pas été rescannées avec la même base. Aucun gain démontré par rapport à V2.

## Reproduction et CI

Construire depuis la racine avec la commande suivante puis reprendre les commandes Bash du job container dans .github/workflows/CI.yml sur Linux avec RUNNER_TEMP défini sur un répertoire temporaire et TRIVY fixé au digest du job.

```sh
docker build --platform linux/amd64 -f Dockerfile.final -t securetask:final .
python -m unittest test_quality_gate
python quality_gate.py reports/trivy.json
```

Le job container est indépendant du job tests existant sur push vers main. Les contrôles Gitleaks, Bandit, pip-audit et Django sont conservés. Le scan peut produire des rapports même en cas d’échec des tests Django. quality_gate.py bloque chaque CRITICAL et chaque HIGH avec FixedVersion non vide. Il échoue aussi si l’inventaire OS ou Python manque. Aucun filtre des vulnérabilités sans correctif. Bash avec pipefail propage l’échec malgré tee. Les deux tests de test_quality_gate.py ont réussi, couvrant cinq cas de sévérité/correctif et un inventaire vide.

actionlint 1.7.12 a validé le workflow. docker compose config -q a validé les deux fichiers Compose séparément. git diff --check sans erreur, avertissements de fin de ligne Windows. Le déclenchement, les contrôles du job existant, le statut des jobs et la disponibilité de l’artifact securetask-security pendant 30 jours restent à vérifier sur GitHub Actions. L’archivage est tenté même en cas d’échec, pour les fichiers effectivement produits. Les nouveaux fichiers locaux doivent être présents dans le dépôt pour cette exécution.

## ZAP Baseline local uniquement

compose.zap.yml est autonome. Son réseau interne ne publie aucun port. Le service staging génère une clé éphémère, migre SQLite dans un tmpfs et vérifie /connexion/. Démarrage et contrôle HTTP réussis, puis arrêt et retrait du conteneur et du réseau dédiés. Les deux exécutions de ZAP sont détaillées ci-dessous. La cible est fixe et le parcours anonyme ne couvre pas les fonctions authentifiées.

Depuis PowerShell, pour lancer la baseline passive sur ce staging uniquement après le build local, utiliser les commandes suivantes. Le téléchargement initial de ZAP requiert un accès au registre depuis Docker. Le dossier de rapports doit être accessible en écriture au conteneur ZAP.

```powershell
New-Item -ItemType Directory -Force reports/zap | Out-Null
try {
    docker compose -f compose.zap.yml up --abort-on-container-exit --exit-code-from zap
    $zapCode = $LASTEXITCODE
} finally {
    docker compose -f compose.zap.yml down
}
Write-Output "Code ZAP $zapCode"
```

Consulter reports/zap/baseline.html et baseline.json. Les codes Baseline sont 0 pour succès, 1 pour alerte classée FAIL, 2 pour avertissements et 3 pour erreur d’exécution. Vérifier aussi les erreurs éventuelles de Compose.

## Campagne ZAP du 24 décembre 2026

ZAP 2.17.1, même digest et même cible http://staging:8000/ avant et après. Chaque exécution a utilisé un staging neuf avec migrations SQLite, contrôle HTTP, puis suppression du conteneur et du réseau dédiés. Les deux parcours anonymes ont vu 13 URL chacun. Rapports HTML et JSON initiaux dans reports/zap-before/ et finaux dans reports/zap/ (baseline.html et baseline.json). Ces fichiers locaux sont ignorés par Git. Les nombres ci-dessous sont les occurrences du champ count de chaque règle dans le JSON.

| Règle | Risque | Avant | Après |
|---|---|---:|---:|
| 10038 CSP absente | Moyen | 5 | 0 |
| 10010 Cookie sans HttpOnly | Faible | 5 | 0 |
| 10036 Version dans Server | Faible | 5 | 5 |
| 10031 Attribut HTML contrôlable | Informatif | 7 | 7 |
| 10111 Requête d’authentification | Informatif | 3 | 3 |
| 10112 Gestion de session | Informatif | 7 | 7 |
| Total | | 32 | 22 |

Les deux exécutions ont retourné 2, avec zéro FAIL et respectivement six et quatre WARN. Une alerte informative peut être classée WARN par la baseline.

- securetask/settings.py active CSRF_COOKIE_HTTPONLY. Les cinq observations concernaient csrftoken. Les formulaires utilisent le champ caché Django. Le JavaScript de SecureTask ne lit pas ce cookie.
- securetask/middleware.py applique une CSP aux pages SecureTask, redirections et erreurs, avec scripts et styles locaux, sans objets, base HTML ni intégration dans un cadre. Les préfixes /admin/ et /api/ gardent leur comportement antérieur car leurs interfaces utilisent des ressources inline. Leur couverture CSP reste à traiter séparément.
- tasks/test_browser_policy.py vérifie les en-têtes et la présence du jeton de formulaire. Image reconstruite après modification, check sans erreur et 12 tests Django réussis sous UID 10001. Les résultats Trivy et SBOM plus haut concernent la construction antérieure aux changements Django.
- 10036 vient du serveur de développement. Prévoir un serveur de production et vérifier son en-tête derrière le proxy HTTPS avant exposition. 10031 concerne les formulaires de connexion et inscription. Conserver l’échappement Django des valeurs réaffichées. Le contrôle passif ne démontre pas une XSS. 10111 et 10112 indiquent des mécanismes attendus. Aucun scan authentifié ni test actif.
- Le job container lance ZAP après le build réussi même si un autre contrôle échoue. Le dossier de sortie est attribué à l’UID ZAP. Cette première version bloquait le job sur tout avertissement. Voir la politique finale ci-dessous. Nettoyage du projet dédié et archivage des deux rapports dans securetask-zap pendant 30 jours avec always(). Aucun changement du seuil Trivy. Workflow validé localement avec actionlint 1.7.12. Exécution sur runner GitHub et récupération des artifacts à confirmer après publication.

## Campagne du 24 décembre 2026 — Gunicorn

Les sections précédentes décrivent les versions historiques. Le build final vérifie désormais 11 wheels, dont Gunicorn 27.0.1, packaging 26.4 et WhiteNoise 6.12.0. Gunicorn utilise deux workers synchrones, un délai de 30 s et un arrêt gracieux de 20 s (25 s côté Docker). Le staging exécute collectstatic et migrate avant démarrage. SECURETASK_STAGING impose SQLite et active WhiteNoise. Le code reste en lecture seule. Le tmpfs privé /run/securetask (0700, UID 10001) reçoit SQLite, les ressources statiques, HOME et TMPDIR. Cela corrige une erreur du socket de contrôle et deux alertes Bandit sur /tmp. Aucun volume supprimé.

### ZAP Baseline 2.17.1

Chaque scan anonyme a parcouru 13 URL et retourné 2 avec zéro FAIL. Chaque dossier contient baseline.html et baseline.json.

| Dossier | WARN | Occurrences |
|---|---:|---:|
| reports/zap-django | 4 | 22 |
| reports/zap-gunicorn-initial | 4 | 19 |
| reports/zap | 3 | 17 |

- 10036, faible, 5 puis 0. Gunicorn indique son nom sans version.
- 10098, moyen, 2 au premier essai puis 0. WhiteNoise permettait toutes les origines sur le CSS et le JS. WHITENOISE_ALLOW_ALL_ORIGINS=False retire cette permission inutile. HTTP 200 vérifié sur la connexion et les deux ressources avec CSP et sans origine générique.
- 10031, informatif, 7. Les formulaires réutilisent des entrées. Le nouveau test vérifie que le nom est échappé et les mots de passe absents des réponses de connexion et inscription invalides. Ce contrôle ne prouve pas l’absence de toute XSS.
- 10111, informatif, 3. Champs d’authentification reconnus. Aucun contournement démontré.
- 10112, informatif, 7. Mécanismes de session détectés. Aucun indice de fuite établi par cette règle. Vérifier Secure et HTTPS sur un environnement TLS.

### Vérifications locales de la première migration

12 tests initiaux réussis puis 13 tests réussis après ajout du contrôle des formulaires. Django check, Bandit, pip-audit, les deux tests du seuil Trivy, Docker build --check, les deux validations Compose et actionlint 1.7.12 réussis. Nouvelle image Gunicorn analysée dans reports/gunicorn/ avec 0 CRITICAL, 53 HIGH sans correctif indiqué, seuil réussi et SBOM de 99 composants. Gitleaks a contrôlé les neuf commits locaux et les fichiers candidats avec masquage des valeurs.

### Signature distante uniquement

CI.yml refuse les droits par défaut. tests et container lisent le dépôt. sign reçoit packages:write et id-token:write. verify reçoit packages:read. Un push ne publie rien. Seul un lancement manuel de CI.yml sur main avec publish_signed coché et tous les contrôles réussis autorise la publication. Protéger main et les workflows, autoriser le dépôt à écrire le package GHCR et vérifier que le workflow existe sur la branche par défaut.

L’archive analysée par Trivy est transférée pour un jour via tested-image et vérifiée par SHA-256 avant docker load. Le job sign pousse le tag sha-<commit> puis signe le digest retourné par GHCR avec Cosign v3.1.7 et OIDC. Une panne après publication peut laisser une image non signée. Exiger la réussite de verify avant utilisation. Le journal public Sigstore peut exposer les métadonnées du dépôt.

Le job verify vérifie le dépôt, le digest, l’identité exacte du workflow sur main et l’émetteur GitHub. Pour reproduire avec Bash et un accès GHCR en lecture, définir REPOSITORY avec la casse GitHub exacte et DIGEST avec le sha256 complet du registre.

```bash
set -euo pipefail
[[ "$DIGEST" =~ ^sha256:[0-9a-f]{64}$ ]]
cosign verify "ghcr.io/${REPOSITORY,,}@$DIGEST" \
  --certificate-identity "https://github.com/$REPOSITORY/.github/workflows/CI.yml@refs/heads/main" \
  --certificate-oidc-issuer https://token.actions.githubusercontent.com
```

Transfert des artifacts, publication GHCR, délivrance OIDC, signature et vérification restent à tester sur GitHub. [GitHub GHCR](https://docs.github.com/en/actions/tutorials/publish-packages/publish-docker-images), [Cosign](https://github.com/sigstore/cosign-installer), [vérification Sigstore](https://docs.sigstore.dev/cosign/verifying/verify/).

## CI finale du 24 décembre 2026

### Décision ZAP

Le job container refuse les fichiers de rapport préexistants, démarre le staging et conserve la sortie numérique de la commande Baseline. Le script zap_gate.py valide le JSON du format ZAP épinglé avant toute acceptation du code 2. Le rapport doit identifier une seule cible http://staging:8000, contenir des points de terminaison et des réponses 2xx pour cette cible. Les erreurs réseau ou de journal attribuées à la cible bloquent le contrôle. Les champs dupliqués, les niveaux inconnus ou incohérents, les listes d’instances absentes et les comptages contradictoires sont rejetés.

| Situation | Résultat |
|---|---|
| HIGH ou MEDIUM | Échec, y compris avec le code ZAP 0 |
| LOW | Avertissement GitHub, identifiant et occurrences dans le bilan. Documenter le contexte et le suivi dans la revue |
| INFO | Conservé avec identifiant et occurrences |
| Code 1, 3 ou autre code inattendu | Échec |
| Code 2 | Accepté seulement après validation, avec alertes présentes et aucune gravité bloquante |
| Rapport absent ou invalide, couverture absente, HTML absent ou vide | Échec du job |

Le JSON et le HTML originaux sont conservés sans filtre. Le script ne réaffiche pas les champs de preuve. La commande Bash utilise pipefail pour propager les échecs à travers tee. Voir [les codes de retour Baseline](https://www.zaproxy.org/docs/docker/baseline-scan/).

### Contrôles locaux

Le nouveau scan anonyme a parcouru 13 URL. Le JSON compte 11 points de terminaison et 75 % de réponses 2xx. Code natif 2, seuil 0, aucune occurrence HIGH, MEDIUM ou LOW. Les 15 INFO concernent les règles 10111 (3), 10112 (5) et 10031 (7). La variation depuis les 17 occurrences précédentes concerne la détection de session et ne démontre pas une correction supplémentaire. Les diagnostics globaux indiquent 12 erreurs consignées et 50 % d’échecs réseau. Un passage de diagnostic sur le réseau interne a relevé des échecs DNS de cfu.zaproxy.org et tel.zaproxy.org, sans erreur mentionnant staging. Ces diagnostics globaux restent visibles. Le scan n’évalue pas les pages authentifiées.

Relecture de trois anciens JSON avec code 2. zap-before (5 MEDIUM) et zap-gunicorn-initial (2 MEDIUM) bloquent. zap-django (5 LOW, règle 10036) avertit sans bloquer. Cette ancienne divulgation de version a été corrigée en migrant vers Gunicorn. Six simulations Bash de la fin de l’étape ont confirmé la propagation des codes, y compris une erreur de scan et un JSON absent.

13 tests Django dans l’image, 10 tests du seuil ZAP et 2 tests du seuil Trivy réussis. Build et contrôle Docker, les deux validations Compose, Bandit, pip-audit et actionlint réussis. Nouveau rapport Trivy dans reports/ci/ avec 0 CRITICAL et 53 HIGH sans correctif indiqué. SBOM CycloneDX de 99 composants. Pour rejouer les contrôles sur les fichiers locaux depuis PowerShell à la racine avec Python actif, utiliser les commandes suivantes.

```powershell
python -m unittest test_zap_gate test_quality_gate
python zap_gate.py reports/zap/baseline.json --exit-code (Get-Content reports/zap-exit.txt)
python quality_gate.py reports/ci/trivy.json
```

### Archivage et publication

| Artifact | Fichiers produits | Durée |
|---|---|---|
| securetask-python | bandit.json, pip-audit.json | 30 jours |
| securetask-security | trivy.json, sbom.cdx.json, gate.txt | 30 jours |
| securetask-zap | baseline.html, baseline.json, zap-exit.txt, zap-gate.txt | 30 jours |

Les trois étapes upload-artifact utilisent always() et une liste explicite de fichiers. Les rapports déjà produits restent éligibles après échec. Une étape interrompue avant génération ne peut pas fournir ses rapports. Gitleaks gère séparément son SARIF expurgé en cas de détection. L’archive tested-image est réservée à la publication manuelle. Un échec des jobs tests ou container bloque sign. verify dépend de sign. Ces conditions et permissions ont été relues dans le YAML. La conservation effective, la signature et la vérification par digest nécessitent GitHub Actions.

### Intégration manuelle

Sur main avec origin, vérifier la sélection avant tout commit. Seul le modèle .env.example est suivi, avec valeurs sensibles vides. Les rapports, bases locales et clés restent exclus. Les commandes suivantes ne déclenchent aucune signature automatique.

```powershell
git status --short
git add -- .github/workflows/CI.yml .gitignore .dockerignore Dockerfile Dockerfile.v2 Dockerfile.final compose.yml compose.zap.yml requirements.txt requirements.linux.lock securetask/settings.py securetask/middleware.py tasks/test_browser_policy.py quality_gate.py test_quality_gate.py zap_gate.py test_zap_gate.py SECURITE-IMAGE.md
git diff --cached --check
git diff --cached --name-status
git commit -m "Finalise la CI SecureTask et les controles Trivy, ZAP et Cosign"
git push origin main
```
