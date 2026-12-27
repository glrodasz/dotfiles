# Vector catalog

Apply only the sections that match the inventory. Each line names the check and the attack
it prevents. This list is a floor. Add vectors specific to the project when the
architecture suggests them.

## Contents

- Identity and sessions
- Authorization and tenant isolation
- Client-reachable data stores
- Injection and output handling
- Browser boundary
- Outbound requests, files and webhooks
- LLM and agent surfaces
- Abuse and resource limits
- Secrets and configuration
- Supply chain and CI/CD
- Deployed services
- Data, logging and detection
- Business logic

## Identity and sessions
- Tokens verified on the server on every request: signature, issuer, audience, expiry.
  *Attack: forged, replayed or cross-app tokens accepted.*
- Session cookies are HttpOnly, Secure and SameSite, and rotate at login. *Attack: session
  theft through XSS, session fixation.*
- Auth provider config: exact callback and logout URLs with no wildcards or retired
  domains, unused login methods disabled (anonymous included), brute-force and
  suspicious-IP protection on, unused applications removed, machine-to-machine apps with
  minimal permissions, sensible token lifetimes. *Attack: OAuth redirect hijack,
  credential stuffing, account takeover.*
- Accounts linked by email only when the email is verified. *Attack: pre-registration
  account takeover.*

## Authorization and tenant isolation
- Every handler requires a session and filters by the user or tenant id from the session,
  never from the request. *Attack: IDOR, reading or changing another account's data.*
- Someone else's resource answers exactly like a missing one. *Attack: enumeration of
  valid ids.*
- The client cannot set owner, role, plan or tenant fields. *Attack: mass assignment,
  privilege escalation.*
- Admin surfaces gated on the server by a stable id, not an email, and answering 404 to
  everyone else. *Attack: privilege escalation, admin discovery.*
- Invitations and share links: single use, expiry, and revoked when their author is
  removed. *Attack: a leaked or old link grants access forever.*

## Client-reachable data stores
- Rules follow least privilege with no collection-wide read or list. *Attack: bypassing
  the API entirely with the public client key.*
- On update, ownership validated on the existing document and on the incoming one.
  *Attack: reassigning a document to steal or plant data.*
- Deployed rules match the rules in the repo. Storage bucket rules get the same review.

## Injection and output handling
- SQL and NoSQL queries, including operator injection through object-shaped bodies.
  Command execution, path traversal, template injection, header injection.
- XSS: raw HTML sinks, markdown rendering, `javascript:` URLs, uploaded SVG. *Attack:
  session theft, actions as the victim.*
- Open redirects in `returnTo` and `next` style parameters. *Attack: phishing from a
  trusted domain, token theft.*
- Formula injection in CSV and spreadsheet exports. *Attack: code or data exfiltration
  when an admin opens the export.*
- User data copied into text formats (prompts, emails, logs) without delimiting.

## Browser boundary
- Origin or CSRF protection on every state-changing request. CORS never reflects arbitrary
  origins with credentials.
- Headers: CSP, HSTS, `frame-ancestors`, `nosniff`. Authenticated responses not cached.
  *Attack: clickjacking, protocol downgrade, cached private data.*
- Public env variables (`NEXT_PUBLIC_`, `VITE_` and similar) and client bundles hold no
  secrets. Source maps not served in production.

## Outbound requests, files and webhooks
- Any server-side fetch of a user-supplied URL: image proxies, link previews, importers,
  image `remotePatterns`. *Attack: SSRF to cloud metadata or internal services.*
- Uploads limited by type and size and not served from the app's origin. *Attack: stored
  XSS, storage exhaustion.*
- Incoming webhooks verify signatures and reject replays. *Attack: forged events such as a
  fake payment.*

## LLM and agent surfaces
- Nothing secret or security-critical lives only in the system prompt. Test asking for the
  prompt, claiming a developer role, and asking for an unrestricted mode. *Attack: direct
  prompt injection.*
- Third-party content entering the context (titles, descriptions, web pages, documents,
  tool results, retrieved chunks, memory) is delimited and treated as data. *Attack:
  indirect prompt injection by anyone who can author that content.*
- Security-relevant facts (age, restrictions, region, plan, tenant) are set by the server
  in session state and never taken from the model or from client-sent filters. *Attack:
  talking the model out of a restriction.*
- Every tool parameter that affects security is validated in code, tools act with the
  user's authority and not the service's, and destructive tools need confirmation.
  *Attack: confused deputy, excessive agency.*
- Model output is treated as untrusted when rendered. Links and images limited to an
  allowlist of domains. *Attack: data exfiltration through a crafted URL, XSS through
  markdown.*
- Per-user limits on requests, input size and tool loops. *Attack: denial of wallet.*
- Safety evaluators count any harmful result, not only the ones that carry a
  classification.
- MCP servers and OAuth: scopes, audience, token lifetime, and trust in tool descriptions
  from servers the owner does not control.

## Abuse and resource limits
- Rate limits per user and per IP. Caps on documents per user, list sizes and text field
  lengths. *Attack: exhausting free-tier quotas, storage or the database.*
- Endpoints that spend external API quota are cached and locked against repeated calls.
- Server memory structures have eviction. *Attack: memory exhaustion.*
- Expensive queries and unbounded pagination.
- A coverage table lists every entry point with its limit, key, window and storage: reads,
  updates, uploads, MCP tools and public forms. "None" is a valid value and stays visible.
  *Attack: the one route without a limit becomes the way in.*
- The counter holds across instances. An in-memory counter on serverless is only a brake,
  unless the service is pinned to one instance. *Attack: requests spread across instances
  and cold starts never reach the limit.*
- Per-account quotas are backed by a global cap when anyone can create accounts.
  *Attack: many free accounts multiply the quota.*
- No user-controlled input in a cache key can force unlimited paid or upstream calls.
  *Attack: a new query parameter on each request misses the cache every time.*
- Public forms that call a third party (newsletter, contact) have a per-IP limit and bot
  protection. *Attack: a bot burns the provider quota and the sender reputation.*
- The limit runs before the expensive call and answers 429 with `Retry-After`. *Attack:
  rejected requests still spend the quota.*
- The client IP comes from a header that the platform sets, not one the caller can forge.
  *Attack: a new `X-Forwarded-For` value on each request resets the per-IP limit.*
- A spending cap stops the service, not only an email alert. *Attack: the bill grows all
  night before anyone reads the alert.*

## Secrets and configuration
- Secrets in the full git history, not only the current tree. Secrets in logs, error
  messages and client bundles.
- Age and rotation of service account keys and API keys.
- Leftover public endpoints: `/openapi.json`, `/docs`, debug routes, verbose health
  checks. *Attack: free reconnaissance.*
- Sensitive files reachable by URL: env files, git metadata, backups, dumps, debug
  endpoints. `references/exposed-paths.md` holds the paths and the signatures that confirm
  them. *Attack: a scanner downloads the credentials, the source code or the database with
  one request.*

## Supply chain and CI/CD
- Dependency audit (`npm audit`, `pip-audit` or the stack's equivalent), lockfiles
  committed, install scripts reviewed.
- Workflows: read-only `permissions` by default, actions pinned by commit, no secrets
  exposed to fork PRs, no `pull_request_target` running untrusted code, no `${{
  github.event.* }}` interpolated into shell. *Attack: a PR from a stranger steals deploy
  credentials.*
- Repo settings: required checks on the main branch, secret scanning with push protection,
  code scanning, Dependabot for every ecosystem in use.

## Deployed services
- **Hosting**: env variables separated between preview and production, previews protected,
  fork protection on, firewall rate rules, and the direct deployment URL enforcing the
  same auth as the custom domain. *Attack: a preview with production secrets, bypassing
  protections through the raw URL.*
- **Cloud and backend platforms**: service accounts with minimal roles, API keys
  restricted by API and referrer, unused sign-in providers off, log retention set, billing
  budget and alerts configured. *Attack: a leaked key with full project access, an
  unbounded bill.*
- **DNS and email**: no dangling records pointing at released resources, SPF, DKIM and
  DMARC if the domain sends mail. *Attack: subdomain takeover, spoofed email.*
- **Console accounts**: MFA on every account that can administer hosting, auth, cloud and
  the repo.

## Data, logging and detection
- Personal data in logs and analytics, retention periods, backups.
- Security events (failed logins, denied access, rate limit hits) are logged, so an attack
  can be noticed.

## Business logic
- Rules enforced only in the UI. Steps that can be skipped or repeated. Race conditions on
  anything redeemable or countable. Limits of a plan checked on the server.
