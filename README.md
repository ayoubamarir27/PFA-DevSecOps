# PFA DevSecOps — SecureTask

Projet de cinquième année CIR à l’EMSI consacré à la mise en place d’une chaîne CI/CD sécurisée. Cette étape livre l’application Django et ses tests. Le workflow existant dans `.github/workflows/CI.yml` reste inchangé. Docker et les scans seront traités séparément.

## Installation sous Windows

Depuis la racine du dépôt dans PowerShell, utiliser Python 3.13. Créer l’environnement avec `py -3.13 -m venv .venv` uniquement s’il est absent. L’appel direct à Python évite d’activer un script ou de modifier la politique PowerShell.

```powershell
$p = ".\.venv\Scripts\python.exe"
& $p -m pip install -r requirements.txt
& $p -m pip check
if (!(Test-Path .env)) {
    & $p -c "import secrets; open('.env','x').write('SECRET_KEY='+secrets.token_urlsafe(64)+'\n')"
}
& $p manage.py migrate
& $p manage.py check
& $p manage.py test
```

- pip installe les versions fixées puis contrôle les dépendances.
- La commande Python crée une clé aléatoire sans l’afficher. Si un fichier .env existe déjà, conserver sa clé. Une clé absente ou vide bloque le démarrage.
- migrate applique les migrations en attente. Après une modification des modèles, créer les migrations avec `& $p manage.py makemigrations tasks`, les relire puis lancer migrate.
- check vérifie la configuration du projet. test construit une base de test distincte et exécute les scénarios automatisés.

## Lancement local

```powershell
$p = ".\.venv\Scripts\python.exe"
$env:DEBUG = "True"
& $p manage.py runserver 127.0.0.1:8000
```

Ouvrir [SecureTask](http://127.0.0.1:8000/). DEBUG permet à runserver de servir le CSS et le JavaScript en développement. Arrêter avec Ctrl+C puis exécuter `Remove-Item Env:DEBUG` pour revenir au réglage du fichier local. En déploiement, garder DEBUG désactivé et prévoir un service de fichiers statiques et HTTPS.

Créer un compte sur /inscription/ puis se connecter. Le tableau de bord affiche les totaux personnels indépendamment des filtres. Rechercher dans les titres et descriptions, combiner statut et priorité, puis cliquer sur un titre pour consulter, modifier ou supprimer après confirmation. Une tâche ouverte dont la date précède le jour local est en retard. Les dates passées sont donc acceptées.

Pour gérer les comptes, lancer `& $p manage.py createsuperuser` et saisir les informations dans les invites. Se connecter à /admin/. Django distingue utilisateurs ordinaires, membres du personnel avec permissions et superutilisateurs. La liste des tâches reste personnelle dans les trois interfaces. La suppression d’un compte entraîne celle de ses tâches par cascade.

## Architecture et fichiers

Le navigateur envoie des requêtes aux routes Django. Les vues HTML et l’API consultent les tâches via la relation personnelle request.user.tasks. L’ORM traduit les opérations pour SQLite ou PostgreSQL.

| Fichier | Rôle |
| --- | --- |
| manage.py | Point d’entrée des commandes Django |
| securetask/settings.py | Applications, base, langue, fuseau Africa/Casablanca, sessions et permissions DRF |
| securetask/urls.py | Routage principal et administration |
| securetask/asgi.py et wsgi.py | Points d’entrée des serveurs Django |
| tasks/apps.py | Déclaration de l’application |
| tasks/models.py | Tâche, propriétaire obligatoire, choix et calcul du retard |
| tasks/migrations/0001_initial.py | Création de la table des tâches |
| tasks/urls.py | Routes HTML et routeur REST |
| tasks/forms.py | Formulaire de tâche et filtres communs |
| tasks/views.py | Inscription, statistiques, pagination et opérations HTML |
| tasks/api.py | Sérialisation, validation et opérations REST |
| tasks/admin.py | Configuration de la liste et attribution du propriétaire |
| tasks/templates/tasks/base.html | Structure, navigation, messages et déconnexion |
| tasks/templates/tasks/home.html | Indicateurs, recherche et tableau paginé |
| tasks/templates/tasks/form.html | Connexion, inscription et édition |
| tasks/templates/tasks/detail.html | Consultation d’une tâche |
| tasks/templates/tasks/delete.html | Confirmation avant suppression |
| tasks/static/tasks/style.css | Mise en page responsive |
| tasks/static/tasks/app.js | Fermeture des messages |
| tasks/tests.py | Authentification, CRUD, validation, accès, CSRF, échappement et ressources HTTP |
| requirements.txt | Versions exactes des dépendances Python |
| .gitignore | Exclusion des secrets, bases locales, caches et environnement |
| .env.example | Noms et valeurs par défaut sans secret |
| .env | Configuration privée locale ignorée par Git |

Les fichiers __init__.py signalent les paquets Python. La base db.sqlite3 reste locale.

## API REST

Après connexion, ouvrir [/api/tasks/](http://127.0.0.1:8000/api/tasks/) dans le même navigateur pour utiliser l’interface DRF. Pour un client JSON, envoyer Accept et Content-Type avec la valeur application/json. Conserver le cookie de session et, pour les écritures, transmettre le cookie csrftoken dans l’en-tête X-CSRFToken sur la même origine.

| Route | Méthodes |
| --- | --- |
| /api/tasks/ | GET pour lister, POST pour créer |
| /api/tasks/{id}/ | GET pour lire, PUT pour remplacer, PATCH pour modifier partiellement, DELETE pour supprimer |

Exemple de corps POST

```json
{"title":"Relire le rapport","description":"","priority":"high","status":"todo","due_date":null}
```

Titre obligatoire de 150 caractères maximum, description limitée à 4 000 caractères, échéance facultative au format AAAA-MM-JJ. Choix de priorité low, normal ou high et de statut todo, active ou done. Exemple de recherche combinée `/api/tasks/?q=rapport&priority=high&status=todo`.

Le serveur attribue le propriétaire depuis la session. Un identifiant étranger renvoie 404, une entrée invalide 400, une session absente ou un échec CSRF sur une écriture authentifiée 403. Django assure le hachage des mots de passe et l’échappement automatique des valeurs dans les templates.

## Configuration des bases et secrets

Les variables du processus priment sur .env. ALLOWED_HOSTS accepte des noms séparés par des virgules sans protocole ni port. SQLite est sélectionné par défaut. Pour PostgreSQL, préparer une base et un utilisateur, puis renseigner dans .env les variables POSTGRES_DB, POSTGRES_USER, POSTGRES_PASSWORD, POSTGRES_HOST et POSTGRES_PORT du modèle .env.example et définir DB_ENGINE=postgresql. Le pilote psycopg est inclus. Vérifier la cible avec `& $p manage.py migrate --plan` puis appliquer migrate. Cette commande crée le schéma et ne transfère pas les données SQLite.

Conserver les secrets hors du dépôt. Une future exécution automatisée devra fournir SECRET_KEY à Django dans son environnement.
