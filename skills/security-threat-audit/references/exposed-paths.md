# Exposed paths

Sensitive files and endpoints that a server can publish by accident.
`scripts/check-exposed-paths.sh` reads its paths, signatures and prefixes from this file, so
this file is the only list to edit.

## Contents

- How the script reads this file
- Env and secrets
- Monorepo prefixes
- Version control
- Config and build
- Backups and dumps
- Debug and admin
- PHP and WordPress
- Indicators of compromise
- Public by design
- Signatures
- Reading the results

## How the script reads this file

- Every table row whose first cell starts with a path in backticks is an entry. A cell can
  hold several paths that share the other columns.
- The Signature column names a pattern from the Signatures section. `none` means that no
  content proves the exposure, so a response is always `REVIEW`.
- `<prefix>`, `<domain>` and `<bundle>` are placeholders that the script replaces.
- The script requests every row, whatever the detected stack, because an old deploy can
  survive on the domain. The exception is a row with the stack `WordPress`, which needs
  the `--wordpress` flag.
- Severity is the starting point. The final rating depends on what the file contains.

## Env and secrets

| Path | Exposes | Signature | Severity | Stack |
|---|---|---|---|---|
| `/.env`, `/env` | Environment variables: API keys, database URLs | `env` | High | Any |
| `/.env.local`, `/.env.production`, `/.env.development`, `/.env.staging`, `/.env.test` | Variables of one environment | `env` | High | Any |
| `/.env.backup`, `/.env.bak`, `/.env.old`, `/.env.save` | Forgotten copies of the env file | `env` | High | Any |
| `/.env.api`, `/.env.brevo` | Variables of one service | `env` | High | Any |
| `/.npmrc` | npm registry token | `npmrc` | High | Node |
| `/.netrc` | Logins for remote hosts | `netrc` | High | Any |
| `/.pypirc` | PyPI upload credentials | `pypirc` | High | Python |
| `/.aws/credentials` | AWS access keys | `aws-credentials` | High | AWS |
| `/.ssh/id_rsa`, `/id_rsa` | SSH private key | `private-key` | High | Any |
| `/.docker/config.json` | Container registry credentials | `docker-auth` | High | Docker |
| `/service-account.json` | Google Cloud service account key | `json-secret` | High | Google Cloud |
| `/credentials.json`, `/secrets.json` | Application credentials | `json-secret` | High | Any |

## Monorepo prefixes

| Path | Exposes | Signature | Severity | Stack |
|---|---|---|---|---|
| `<prefix>/.env`, `<prefix>/.env.production` | Environment variables of one package | `env` | High | Monorepo |

The script combines the row above with each prefix below. Add the real folders of the
audited repo with `--prefix /folder`, once per folder.

```prefixes
/api
/app
/apps/web
/apps/api
/frontend
/backend
/server
/remix
/src
/config
```

## Version control

| Path | Exposes | Signature | Severity | Stack |
|---|---|---|---|---|
| `/.git/config`, `/.git.bak/config` | Remote URL, sometimes with a token. The repo is probably downloadable | `git-config` | High | Git |
| `/.git/HEAD` | Current branch. The repo is probably downloadable | `git-head` | High | Git |
| `/.git/index` | List of every tracked file | `git-index` | High | Git |
| `/.git/logs/HEAD` | Commit history with names and emails | `git-log` | High | Git |
| `/.svn/entries` | Subversion working copy | `svn-entries` | High | Subversion |
| `/.svn/wc.db` | Subversion database with every file path | `sqlite` | High | Subversion |
| `/.hg/requires` | Mercurial repository | `hg-requires` | High | Mercurial |

## Config and build

| Path | Exposes | Signature | Severity | Stack |
|---|---|---|---|---|
| `/config.json` | Application config. Public client config is normal | `json-secret` | Medium | Any |
| `/config.yml` | Application config | `yaml-secret` | Medium | Any |
| `/docker-compose.yml` | Services, ports, sometimes passwords | `docker-compose` | Medium | Docker |
| `/Dockerfile` | Build steps and internal paths | `dockerfile` | Low | Docker |
| `/package.json` | Dependencies and versions | `package-json` | Low | Node |
| `/vercel.json` | Routes and hosting config | `vercel-json` | Low | Vercel |
| `/.vercel/project.json` | Project and team ids | `vercel-project` | Low | Vercel |
| `/netlify.toml` | Build and redirect config | `netlify-toml` | Low | Netlify |
| `/web.config` | IIS config, sometimes connection strings | `web-config` | Medium | IIS |
| `/.htpasswd` | Password hashes | `htpasswd` | High | Apache, nginx |
| `/.DS_Store` | File names of the folder | `ds-store` | Low | Any |
| `/.vscode/sftp.json` | Server host, user, sometimes a password | `sftp-json` | High | Any |
| `/terraform.tfstate` | Infrastructure state with secrets in plain text | `tfstate` | High | Terraform |
| `<bundle>.map` | Original source code of the client | `source-map` | Low | Any |

The script reads the home page, takes up to 10 same-origin script bundles and requests
each one with `.map` appended. It does not see bundles that only load on other pages.

## Backups and dumps

| Path | Exposes | Signature | Severity | Stack |
|---|---|---|---|---|
| `/backup.zip`, `/www.zip`, `/site.zip`, `/<domain>.zip` | Copy of the site and its config | `zip` | High | Any |
| `/backup.tar.gz` | Copy of the site and its config | `gzip` | High | Any |
| `/backup.sql`, `/dump.sql`, `/db.sql`, `/database.sql` | Database dump | `sql-dump` | High | Any |
| `/db.sqlite` | Whole database | `sqlite` | High | Any |
| `/backup`, `/bk`, `/bc`, `/old`, `/files`, `/uploads` | Directory listing | `dir-listing` | Medium | Any |
| `/backup/`, `/bk/`, `/bc/`, `/old/`, `/files/`, `/uploads/` | Directory listing. Servers often redirect the form without the slash here | `dir-listing` | Medium | Any |

## Debug and admin

| Path | Exposes | Signature | Severity | Stack |
|---|---|---|---|---|
| `/server-status` | Live requests and client IPs | `server-status` | Medium | Apache |
| `/actuator/env` | Application properties | `actuator-env` | High | Spring Boot |
| `/actuator/heapdump` | Process memory with live secrets. If it is open, one GET makes the server write a dump | `heapdump` | High | Spring Boot |
| `/debug/pprof/` | Runtime profiles and memory | `pprof` | Medium | Go |
| `/debug/vars` | Command line and memory metrics | `expvar` | Medium | Go |
| `/_profiler/` | Requests, sessions and config | `symfony-profiler` | High | Symfony |
| `/telescope` | Requests, queries and logs | `telescope` | High | Laravel |
| `/phpinfo.php`, `/info.php` | PHP config and environment variables | `phpinfo` | Medium | PHP |
| `/phpmyadmin/` | Database admin login | `phpmyadmin` | Medium | PHP |
| `/adminer.php` | Database admin login | `adminer` | Medium | PHP |
| `/admin/` | Admin panel | `none` | Low | Any |
| `/graphql` | GraphQL endpoint. Review introspection by hand | `none` | Low | GraphQL |
| `/openapi.json`, `/swagger.json` | Map of the API | `openapi` | Low | Any |

## PHP and WordPress

Pass `--wordpress` only if the inventory includes WordPress.

| Path | Exposes | Signature | Severity | Stack |
|---|---|---|---|---|
| `/wp-login.php` | Login page, a brute-force target | `none` | Low | WordPress |
| `/xmlrpc.php` | Remote API, a brute-force amplifier | `none` | Low | WordPress |
| `/wp-config.php.bak`, `/wp-config.php~` | Database password and auth keys | `wp-config` | High | WordPress |
| `/wp-content/debug.log` | Errors, internal paths, sometimes user data | `php-log` | Medium | WordPress |
| `/wp-json/wp/v2/users` | Usernames | `wp-users` | Low | WordPress |

## Indicators of compromise

| Path | Exposes | Signature | Severity | Stack |
|---|---|---|---|---|
| `/simple.php`, `/chosen.php`, `/this_is_a_new_hello_world.php` | Possible webshell | `none` | High | Any |
| `/wp-content/plugins/hellopress/wp_filemanager.php` | Possible webshell in a fake plugin | `none` | High | Any |

A webshell is a page that lets an attacker run commands on the server. If one of these
paths answers 200 and the owner does not recognize the file, treat it as a possible
webshell, not as an exposed file. Tell the owner at once. Only establish that the path
exists. Never send it parameters, open it in a browser or interact with it.

## Public by design

These paths are not findings by themselves, and the script does not request them:

- `/robots.txt`
- `/sitemap.xml`
- `/llms.txt`
- `/ai.txt`
- `/.well-known/security.txt`

A login page, or an API that the owner documents on purpose, is not a finding either.

## Signatures

Each line holds a name, a body type and an extended regular expression that `grep -E`
matches line by line. The type `text` rejects a body that is an HTML page. The type `any`
accepts every body. `\xNN` stands for one byte.

```signatures
env               text  ^(export +)?[A-Z_][A-Z0-9_]*[[:space:]]*=
npmrc             text  (_authToken|_auth|_password|registry)[[:space:]]*=
netrc             text  ^[[:space:]]*machine[[:space:]]+[^[:space:]]+
pypirc            text  ^\[(distutils|pypi|testpypi)\]
aws-credentials   text  ^[[:space:]]*aws_(access_key_id|secret_access_key)[[:space:]]*=
private-key       text  -----BEGIN [A-Z ]*PRIVATE KEY-----
docker-auth       text  "(auths|credHelpers|credsStore)"[[:space:]]*:
json-secret       text  "[A-Za-z0-9_.-]*([Ss]ecret|SECRET|[Tt]oken|TOKEN|[Pp]assword|PASSWORD|[Pp]rivate_?[Kk]ey|PRIVATE_KEY|[Aa]pi_?[Kk]ey|API_KEY)[A-Za-z0-9_.-]*"[[:space:]]*:
yaml-secret       text  ^[[:space:]]*[A-Za-z0-9_.-]*([Ss]ecret|SECRET|[Tt]oken|TOKEN|[Pp]assword|PASSWORD|[Pp]rivate_?[Kk]ey|PRIVATE_KEY|[Aa]pi_?[Kk]ey|API_KEY)[A-Za-z0-9_.-]*[[:space:]]*:
git-config        text  ^[[:space:]]*\[core\]
git-head          text  ^(ref: refs/|[0-9a-f]{40}([0-9a-f]{24})?[[:space:]]*$)
git-index         text  ^DIRC
git-log           text  ^[0-9a-f]{40,64} [0-9a-f]{40,64}
svn-entries       text  ^(8|9|1[0-2])[[:space:]]*$
hg-requires       text  ^(revlogv[0-9]|dotencode|fncache|generaldelta|share-safe)
sqlite            text  ^SQLite format 3
docker-compose    text  ^services:
dockerfile        text  ^FROM [^[:space:]]+
package-json      text  "(dependencies|devDependencies|scripts)"[[:space:]]*:
vercel-json       text  "(rewrites|redirects|headers|builds|routes|crons|functions|framework)"[[:space:]]*:
vercel-project    text  "projectId"[[:space:]]*:
netlify-toml      text  ^[[:space:]]*\[+(build|redirects|headers|context|functions|plugins)
web-config        any   <configuration[ >]
htpasswd          text  ^[^:[:space:]]+:(\$(apr1|2[aby]|5|6)\$|\{SHA\})
ds-store          text  ^.{4}Bud1
sftp-json         text  "(host|remotePath|username)"[[:space:]]*:
tfstate           text  "terraform_version"[[:space:]]*:
source-map        text  "(sources|sourcesContent|mappings)"[[:space:]]*:
zip               text  ^PK\x03\x04
gzip              text  ^\x1f\x8b
sql-dump          text  (CREATE TABLE|INSERT INTO|PostgreSQL database dump|MySQL dump|MariaDB dump)
dir-listing       any   (Index of /|Directory listing for /|<title>(Index of|Listing directory|Files within))
server-status     any   Apache Server Status
actuator-env      text  "propertySources"[[:space:]]*:
heapdump          text  ^JAVA PROFILE
pprof             any   (Types of profiles available|<title>/debug/pprof/)
expvar            text  "(memstats|cmdline)"[[:space:]]*:
symfony-profiler  any   Symfony Profiler
telescope         any   <title>[^<]*Telescope
phpinfo           any   (phpinfo\(\)|<h1[^>]*>PHP Version)
phpmyadmin        any   <title>[^<]*phpMyAdmin
adminer           any   <title>[^<]*Adminer
openapi           text  "(openapi|swagger)"[[:space:]]*:
wp-config         text  DB_(PASSWORD|NAME|USER)
php-log           text  PHP (Notice|Warning|Deprecated|Fatal error|Parse error)
wp-users          text  "slug"[[:space:]]*:
```

## Reading the results

| Class | Meaning | What to do |
|---|---|---|
| `EXPOSED` | 200 or 206, and the signature matches | Follow "If a secret is exposed" in `SKILL.md`. For a file without secrets, rate its content |
| `REVIEW` | A response unlike the baseline with no signature, or any 401, 403 or 5xx | Look at it with the owner. A 403 proves neither that the file exists nor that it is safe |
| `REDIRECT` | 3xx | If the target host is in the inventory, run the script against that host too |
| `NOT EXPOSED` | 404, 410 or the same response as the baseline | Nothing |
| `ERROR` | Timeout, 429 or network failure | The path is untested. Lower the pace and run it again. Never count it as passed |

The baseline is the response to random paths that do not exist. It reveals sites that
answer 200 to everything, such as a single-page app.
