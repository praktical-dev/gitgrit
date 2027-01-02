# Changelog

Every released version of GitGrit, newest first. A version is released by pushing its tag
`vX.Y.Z`, which deploys it to app.gitgrit.dev. Each entry is a merged change; the linked pull
request has the detail. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/)
and the versions [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.37.0] - 2027-01-02

- Marketplace: 230 ready-made standards instead of 26, for security, compliance, reliability, Kubernetes, Docker, Terraform, Python, Django, JavaScript, CI/CD and more, each checked on real repositories. Every one says why it matters, how to fix it, where to read more and how important we'd make it
- Browse the Marketplace by label. Labels replace packs, also in the API (`marketplace/packs/…` is gone) and the command line: `gitgrit marketplace list --label docker`, `gitgrit marketplace install <standard>...`
- Labels can wear a picture, from the library or your own
- Your own standards can say how to fix a failure and where to read more, in the app and through the API
- New filter **Technologies**: a standard for Kubernetes, Terraform, Docker and others runs only on projects that use it. Updating an installed Marketplace standard brings its filter along
- New result **Does not apply**: a standard that finds nothing to check returns `{"applicable": False, "message": "…"}`, and is left out of the grade
- A project's languages are read again on every push, not only when it is added. A project whose list was out of date may start or stop running some standards on its next push
- From five standards on, a commit is downloaded once and shared by them all, instead of each reading it file by file: far fewer requests to GitHub and GitLab

## [0.36.0] - 2027-01-02

- Roles: two new ones, **Maintainer** and **Viewer**. Maintainers decide what is enforced: they write, change and detach standards, remove projects, and manage stacks and reports. Members add projects, attach standards and run checks. Viewers only look. Everyone who was a member is now a maintainer, so nobody loses anything; new invitations start as Member
- Picking a role shows what each one can do, changing one lists what the person gains or loses, and "What each role can do" compares them all
- Workspace API tokens have a role: viewer, member or maintainer. Existing tokens are maintainers, new ones start as Member
- Pages show only what your role can do, and the API refuses the same things

## [0.35.0] - 2027-01-02

- Guided tour: whoever starts a workspace is led, on the real pages, from installing standards to a first grade with its evidence, a standard of their own, a compliance report, a connected agent and how to read the dashboard. It lights the button to click next and never opens a page for you. Everyone who joins later gets a short tour of what is there. "Take the tour" in the profile menu starts it again
- New page "Connect your agent": install the command line, sign in, and the note to put in `AGENTS.md`
- New Standard: **Start from an example** fills in a small standard that works and records evidence
- Pre-flight checklist: standards first, then the connection and the project
- Admin, **Guided tour**: every tour taken, step by step, with its time, rating and comment, then the totals. The tour ends by asking how useful it was, and ending it early asks why; both can be skipped. People, workspaces and comments are cleared after 12 months (`TOUR_RUN_RETENTION_DAYS`). Nothing leaves your own instance's database, except comments, which reach your superusers by email like feedback does
- Clark, GitGrit's badger, answers the feedback button, with a link to the docs at the top of the chat
- Staging links to staging: `DOCS_URL` is the website the app links to, and `DOCS_APP_URL` the app the website links to. Both default to production
- Privacy Policy: what the guided tour records, why, and for how long

## [0.34.1] - 2027-01-01

- Standards that `import yaml` work again: 0.34.0 left the library out of the sandbox

## [0.34.0] - 2027-01-01

- AI standards no longer end in an error when the model leaves the verdict out of its answer: it is asked again
- AI providers are called by GitGrit's own small client instead of LiteLLM, which is gone along with the 30 or so packages it brought
- AI runs cost fewer tokens on every provider: the model answers in its last turn instead of an extra one, and file lists and contents are sent more compactly. `list_files` takes an optional directory
- AI runs on Claude read the conversation so far from the prompt cache, at a tenth of the input price or less, and every run records its cached tokens
- New AI providers: xAI, DeepSeek, Groq, OpenRouter and any OpenAI-compatible endpoint
- Google Vertex AI works: it signs in with a service account, whose key stays out of the sandbox

## [0.33.0] - 2027-01-01

- Evidence: every result shows the exact lines and files it rests on, read back and verified by GitGrit at the commit the run read
- Compliance reports: pick standards by label and projects by stack, see results and gaps with their evidence, as of any past day; save copies, PDF and JSON
- Marketplace standards record evidence: update the ones you installed to get it
- A run started without a commit (attaching a standard, **Run**) reads the commit its check names, not wherever the branch is by then
- Delivery metrics: each new version uploaded to an artifact project's default branch counts as a delivery
- Privacy Policy and DPA: what evidence GitGrit stores, why, and for how long

## [0.32.1] - 2027-01-01

- Dashboard: fits phones and tablets (gauges, tables, AI budgets and the stack map), and nothing on it covers the navbar when it scrolls

## [0.31.1] - 2026-12-21

- gitgrit.dev: "Built by Praktical" in the footer, from @praktical/site-kit 0.2.0 ([#268](https://github.com/praktical-dev/gitgrit/pull/268))

## [0.31.0] - 2026-12-21

- Search engines are told not to index an instance (`X-Robots-Tag: noindex`) unless `GITGRIT_SEARCH_INDEXING=True`: staging and self-hosted installations stay out of Google
- `/.well-known/security.txt` (RFC 9116) says where to report a security problem; `GITGRIT_SECURITY_CONTACTS` sets the contacts on a self-hosted installation
- CI: GitGrit checks every commit; nothing is published, deployed or released when it fails ([#262](https://github.com/praktical-dev/gitgrit/pull/262))
- Site: `/features/analytics/` sends visitors to `/features/dashboard/`, names it as canonical, and is out of the sitemap, so Google stops treating it as a copy

## [0.30.0] - 2026-12-19

- Standard runs: start fast, run several at once, and dashboards that show why ([#261](https://github.com/praktical-dev/gitgrit/pull/261))

## [0.29.0] - 2026-12-18

- gitgrit.dev: cookie banner and accessibility menu from @praktical/site-kit ([#260](https://github.com/praktical-dev/gitgrit/pull/260))
- gitgrit check: safe to gate CI (follow the commit's check, fail closed) ([#259](https://github.com/praktical-dev/gitgrit/pull/259))
- Drop the CLA: contributions come in under MIT ([#258](https://github.com/praktical-dev/gitgrit/pull/258))

## [0.28.3] - 2026-12-16

- Point to the renamed GitHub org, praktical-dev ([#257](https://github.com/praktical-dev/gitgrit/pull/257))

## [0.28.2] - 2026-12-07

- Read the visitor's real IP from a configured header for allauth rate limits
- Cloudflare Turnstile on password signup to stop bot signups

## [0.28.1] - 2026-12-06

- Landing page: flip through real app screens ([#248](https://github.com/praktical-dev/gitgrit/pull/248))

## [0.28.0] - 2026-12-03

- Email superusers when a new user is created
- Anyone signed in can start their own workspace, whatever the signup mode
- Free plan: Usage shows used X of 3,000 runs this month
- Feedback as a chat, with a superuser email and a Basecamp line
- Signup needs only email confirmation, no admin approval
- Free plan: nightly cleanup of results older than 14 days
- Self-serve: Create a new account on sign-in, and a new workspace opens on its checklist
- Free plan: runs pause once the month's 3,000 are used
- Self-serve: join requests show in the notification bell
- Free plan: self-serve workspaces hold at most 3 projects
- Self-serve: owners and admins approve or decline join requests
- Self-serve: welcome window for a new user with no workspace
- Self-serve: ask to join a workspace by its owner's username or email
- Self-serve: a new user can create their own workspace
- Site: Book a demo stands out
- GitHub Marketplace webhook: log plan events for the listing

## [0.27.7] - 2026-12-01

- Sandbox runner follows the active Docker context ([#245](https://github.com/praktical-dev/gitgrit/pull/245))
- Security hardening: fix Trivy findings and scan in CI ([#246](https://github.com/praktical-dev/gitgrit/pull/246))

## [0.27.6] - 2026-12-01

- docs: Try It Locally works on macOS Docker setups ([#244](https://github.com/praktical-dev/gitgrit/pull/244))

## [0.27.5] - 2026-12-01

- Docs: Try It Locally guide; README points at the docs site ([#243](https://github.com/praktical-dev/gitgrit/pull/243))

## [0.27.4] - 2026-11-26

- Site analytics: Reject on a page where PostHog runs clears it for good ([#242](https://github.com/praktical-dev/gitgrit/pull/242))

## [0.27.3] - 2026-11-26

- EU compliance: Spanish provider, strict consent, no third-party requests ([#241](https://github.com/praktical-dev/gitgrit/pull/241))

## [0.27.2] - 2026-11-26

- Site analytics: cookie consent, session replay, and PostHog managed proxy ([#240](https://github.com/praktical-dev/gitgrit/pull/240))
- Docs: add "Made by Praktical" section with our other products

## [0.27.1] - 2026-11-25

- Docs: delivery metrics, refreshed screenshots and videos ([#238](https://github.com/praktical-dev/gitgrit/pull/238))
- Worker: emit the liveness heartbeat from the process ([#222](https://github.com/praktical-dev/gitgrit/pull/222))

## [0.27.0] - 2026-11-24

- Delivery metrics: DORA deployment frequency and lead time, PR flow, running version ([#237](https://github.com/praktical-dev/gitgrit/pull/237))

## [0.26.0] - 2026-11-23

- Scheduled standards: run on a cron schedule, carried into the score ([#236](https://github.com/praktical-dev/gitgrit/pull/236))
- Dashboard: clamp the Why column with See more ([#235](https://github.com/praktical-dev/gitgrit/pull/235))

## [0.25.0] - 2026-11-23

- Migrations: drop the component tables (phase 2) ([#233](https://github.com/praktical-dev/gitgrit/pull/233))
- Workspace picker: pin workspaces to the top; support workspaces last ([#232](https://github.com/praktical-dev/gitgrit/pull/232))

## [0.24.0] - 2026-11-23

- A whole-repository project keeps only its root component's stacks ([#231](https://github.com/praktical-dev/gitgrit/pull/231))
- Monorepo projects: a project at a root path inside a repository ([#230](https://github.com/praktical-dev/gitgrit/pull/230))

## [0.23.0] - 2026-11-23

- Order checks and scores by when the run ran, not the commit time
- Run the time zone migration after 0057_workspace_usage
- Run all attached standards on attach/save/activate so the score isn't an error
- Move the time zone reminder out of the feature
- Invitation email: expiry date in the reader's time zone
- Time zone reminder through events, in every workspace
- Ask for the user's time zone once
- User time zone: independent of who uses it
- Profile: pick your time zone
- Store the user's time zone on User
- Add UserTimeZone: the time zone a user reads emails in
- Pin tzdata so time zone data ships with the app

## [0.22.0] - 2026-11-21

- Pricing page: Free, Team, Business and Enterprise, in USD and EUR ([#225](https://github.com/praktical-dev/gitgrit/pull/225))
- Docs: every feature documented, with screenshots and videos ([#224](https://github.com/praktical-dev/gitgrit/pull/224))

## [0.21.1] - 2026-11-21

- Landing page: Book a demo, tighter hero, collapsible FAQ ([#223](https://github.com/praktical-dev/gitgrit/pull/223))

## [0.21.0] - 2026-11-20

- Usage metering: projects, executions and run time per workspace ([#221](https://github.com/praktical-dev/gitgrit/pull/221))

## [0.20.5] - 2026-11-20

- Site: llms.txt, homepage definition, FAQ and schema ([#219](https://github.com/praktical-dev/gitgrit/pull/219))
- Docs: compare pages vs OpenSSF Scorecard, Cortex and Backstage scorecards ([#220](https://github.com/praktical-dev/gitgrit/pull/220))

## [0.20.4] - 2026-11-20

- Worker: finish dependency inference successfully when AI cannot run ([#218](https://github.com/praktical-dev/gitgrit/pull/218))

## [0.20.3] - 2026-11-20

- Site: name docs CTA events and block PostHog off gitgrit.dev ([#217](https://github.com/praktical-dev/gitgrit/pull/217))
- Docs: clearer CodeRabbit comparison snippet and FAQ ([#216](https://github.com/praktical-dev/gitgrit/pull/216))
- Site: homepage search title and description ([#215](https://github.com/praktical-dev/gitgrit/pull/215))

## [0.20.2] - 2026-11-18

- Site: cookieless PostHog analytics on gitgrit.dev ([#214](https://github.com/praktical-dev/gitgrit/pull/214))

## [0.20.1] - 2026-11-18

- Use cases: hub and eight pages around four core needs ([#212](https://github.com/praktical-dev/gitgrit/pull/212))

## [0.20.0] - 2026-11-16

- Smart tables for Projects, Stacks, Standards and Marketplace: filter, sort, group, bulk edit ([#210](https://github.com/praktical-dev/gitgrit/pull/210))
- Revert "Docs site: use cases hub and nine use case pages" ([#206](https://github.com/praktical-dev/gitgrit/pull/206))
- CI: store CLA signatures on the cla-signatures branch ([#208](https://github.com/praktical-dev/gitgrit/pull/208))
- Site: unique meta descriptions and shorter compare-page titles
- Contact email is kfir@praktical.dev
- Docs site: use cases hub and nine use case pages

## [0.19.1] - 2026-11-16

- Settings: show the Add Provider button is busy
- Settings: reopen the open section after a reload
- Settings: remove Git connection in place
- Settings: update connection token in place
- Settings: save LLM roles in place
- Show times in the viewer's browser time zone, keeping each format
- Notify when a Required standard could not run
- Run worker jobs one at a time

## [0.19.0] - 2026-11-13

- API and CLI: stack management ([#199](https://github.com/praktical-dev/gitgrit/pull/199))
- API and CLI: LLM providers and roles ([#198](https://github.com/praktical-dev/gitgrit/pull/198))
- API and CLI: overview, AI usage and budgets, stacks ([#197](https://github.com/praktical-dev/gitgrit/pull/197))
- Theme: status colours from the health palette, no red ([#196](https://github.com/praktical-dev/gitgrit/pull/196))
- Dashboard: AI fuel tanks, the low-fuel lamp and AI usage ([#195](https://github.com/praktical-dev/gitgrit/pull/195))
- Settings: AI budgets inside LLM Providers ([#194](https://github.com/praktical-dev/gitgrit/pull/194))
- Settings: add an LLM provider from a button and dialog ([#193](https://github.com/praktical-dev/gitgrit/pull/193))
- AI usage: tokens per model, budgets, and no budget no runs ([#192](https://github.com/praktical-dev/gitgrit/pull/192))
- Dashboard: a car-dashboard cockpit ([#191](https://github.com/praktical-dev/gitgrit/pull/191))
- Score tones: Michal's cockpit palette, app-wide ([#190](https://github.com/praktical-dev/gitgrit/pull/190))
- Stack page: overview header, components by health, map below ([#189](https://github.com/praktical-dev/gitgrit/pull/189))
- Notifications pane: drop Needs attention and its unused reads ([#188](https://github.com/praktical-dev/gitgrit/pull/188))
- Dashboard: health bar + stacks worst first, map off for now ([#187](https://github.com/praktical-dev/gitgrit/pull/187))

## [0.18.4] - 2026-10-29

- Send session and CSRF cookies only over https

## [0.18.3] - 2026-10-29

- Docs: share cards (og:image) for every page ([#179](https://github.com/praktical-dev/gitgrit/pull/179))

## [0.18.2] - 2026-10-29

- Docs: version stylesheet URLs by content hash ([#177](https://github.com/praktical-dev/gitgrit/pull/177))
- Docs: mobile header, menu and footer ([#176](https://github.com/praktical-dev/gitgrit/pull/176))

## [0.18.1] - 2026-10-29

- Docs: What's New page from GitHub releases ([#175](https://github.com/praktical-dev/gitgrit/pull/175))
- Landing page: engineering standards platform story + compare pages ([#172](https://github.com/praktical-dev/gitgrit/pull/172))

## [0.18.0] - 2026-10-29

- Standards: GitHub-like filter search and bulk edit ([#174](https://github.com/praktical-dev/gitgrit/pull/174))

## [0.17.0] - 2026-10-29

- Artifact projects: check uploaded builds against your standards ([#173](https://github.com/praktical-dev/gitgrit/pull/173))
- Keep the sandbox name out of the test-run API description
- Revert "Merge pull request #165 from kfirzvi-com/soc2/prod-approval"
- Revert "Merge pull request #166 from kfirzvi-com/soc2/security-headers"
- Revert "Merge pull request #167 from kfirzvi-com/soc2/fix-xss"
- Revert "Merge pull request #168 from kfirzvi-com/soc2/security-txt"
- Revert "Merge pull request #169 from kfirzvi-com/soc2/secrets-out-of-logs"
- Revert "Merge pull request #170 from kfirzvi-com/soc2/llm-test-runs-admin-only"
- Drop the sandbox name from the test-run API description
- Production deploys wait for a reviewer's approval (SOC 2 CC8)
- Give LLM keys to editor/API test runs only for owners and admins
- Move the admin-only LLM test-run rule to its own branch
- Keep secrets out of logs and stored errors
- Publish security.txt and a /security/ disclosure route
- Fix stored XSS: escape customer text in scripts, handlers and links
- Add security headers: HSTS, CSP, Permissions-Policy, secure cookies

## [0.16.1] - 2026-10-25

- Overview: the graded score card is as tall as its content ([#163](https://github.com/praktical-dev/gitgrit/pull/163))

## [0.16.0] - 2026-10-25

- Scores: one health scale, one outcome per commit, letters or numbers ([#162](https://github.com/praktical-dev/gitgrit/pull/162))
- Letters and visual design: grades A+ to F, Overview redesign ([#161](https://github.com/praktical-dev/gitgrit/pull/161))
- Results tab: runs grouped worst first, importance on each run, dates ([#160](https://github.com/praktical-dev/gitgrit/pull/160))
- One way to show a score: SCORE_REPRESENTATION ([#159](https://github.com/praktical-dev/gitgrit/pull/159))
- Edge CLI builds ignore the edge tag ([#158](https://github.com/praktical-dev/gitgrit/pull/158))
- Project score: a Required failure fails the project, otherwise an importance-weighted average ([#157](https://github.com/praktical-dev/gitgrit/pull/157))
- Attached standards get an importance: Required, Major or Minor ([#156](https://github.com/praktical-dev/gitgrit/pull/156))

## [0.15.0] - 2026-10-19

- Quick Start walkthrough, Command Line docs, and a smoother first connection ([#153](https://github.com/praktical-dev/gitgrit/pull/153))
- CLI and public API: connect platforms, add projects, use the marketplace ([#152](https://github.com/praktical-dev/gitgrit/pull/152))

## [0.14.0] - 2026-10-15

- Tell the deploy which branch or tag it came from ([#148](https://github.com/praktical-dev/gitgrit/pull/148))
- Gated access: approval, workspace roles and invitations, admin dashboard, email ([#147](https://github.com/praktical-dev/gitgrit/pull/147))

## [0.13.2] - 2026-10-15

- Answer tool calls past the cap, and run the loop tests in CI
- Keep the loop's tools on the final-answer call

## [0.13.1] - 2026-10-14

- Dashboard: show when the map was last rebuilt and let superusers refresh it

## [0.13.0] - 2026-10-12

- Archive standards instead of deleting them ([#142](https://github.com/praktical-dev/gitgrit/pull/142))
- install.sh: retry downloads and never hang on a stalled one ([#141](https://github.com/praktical-dev/gitgrit/pull/141))
- Public API, OAuth CLI login, API tokens and the gitgrit CLI; retire MCP ([#140](https://github.com/praktical-dev/gitgrit/pull/140))
- Project page: health per branch, commits with their checks ([#139](https://github.com/praktical-dev/gitgrit/pull/139))
- Notification center ([#137](https://github.com/praktical-dev/gitgrit/pull/137))
- Ignore pushes that delete a branch

## [0.12.3] - 2026-10-10

- Log background job successes as a worker heartbeat
- Give each background job a fresh DB connection

## [0.12.2] - 2026-09-23

- Ask for the agent's final answer as plain JSON, and retry Gemini 429s
- Reject models the provider refuses for lack of credit, and say why
- Show only the models the API key can actually use

## [0.12.1] - 2026-09-22

- Discover Gemini models with an API key only
- feat(diagram): show monorepo components with their repository, add topology eval
- refactor: architecture inference behind ports, with component discovery
- fix(webhooks): report removed projects, not cascaded rows
- feat: introduce Component — the deployable unit inside a project
- Refuse to save a dependency map the model never grounded in the repo
- Log the sweep's twin collision without a traceback so CI stops hanging
- Never move a graph job from doing back to todo; unwedge stalled jobs

## [0.12.0] - 2026-09-16

- Run standards in the background instead of inside the request

## [0.11.1] - 2026-09-14

- Run standards at the event's branch and match the Branch/Tag Filter against it

## [0.11.0] - 2026-09-10

- fix: show webhook as active for GitHub App projects
- Don't show the page loader when opening the workspace switcher
- Stack project picker: bulk buttons in footer, lifecycle instead of tags
- Fix InternalError when adding several projects to a stack
- Stacks: edit name and pick projects in a modal
- Show runtime log entries in Execution Log

## [0.9.2] - 2026-09-08

- Let superusers switch into any workspace as a logged support view
- Add search to the workspace switcher

## [0.9.1] - 2026-09-02

- Improve the Manage standards modal
- Rename "Attach standards" button to "Manage standards"
- Show the loading screen while standards run
- Add "New Standard" button to Attach standards modal
- Add a "Select all" button to the standard picker

## [0.9.0] - 2026-08-28

- Rename Branch Filter to Branch/Tag Filter
- Enforce that draft standards are always disabled
- Fix edit form silently re-enabling a disabled standard
- test: coverage-run triggers, save choke point, and summary math
- feat: surface coverage-run summaries to users and MCP
- feat: publish coverage changes from attach, save, and toggle surfaces
- feat: coverage-run subscribers — run the delta on attach/save/activate
- feat: coverage-change domain events; event bus returns handler results
- Surface inactive standards throughout the attach flow
- Rework standard picker into a sortable table
- test: backfill migration attaches existing project/standard pairs
- feat: scoring reads count only attached standards
- feat: attach-standards web UI on project page and add-project flow
- feat: MCP/plugin surface serves only attached standards
- feat: engine runs only attached standards
- feat: attach standards to projects — model + migrations

## [0.8.1] - 2026-08-18

- fix(ci): a release tag must always publish and deploy the app ([#93](https://github.com/praktical-dev/gitgrit/pull/93))

## [0.8.0] - 2026-08-18

- Revert the Solutions section and Book-a-consult popup from the site ([#92](https://github.com/praktical-dev/gitgrit/pull/92))
- fix: switch workspace navigates to the new workspace's dashboard
- feat: GitHub App platform connections ([#90](https://github.com/praktical-dev/gitgrit/pull/90))
- refactor: rename the Policy domain to Standard
- site: hero video controls + fix hero copy grammar
- site: fix solutions copy — credible cost numbers, drop compliance framing, hub headline, seniors visual
- site: update solutions pages copy
- feat(settings): group workspace settings into navigable collapsible sections
- Set consult popup heading to "Let's Talk Standards"
- Reword consult popup to be more inviting
- Rename popup "Work email" field to "Email"
- Style "Book a consult" trigger as a blue outline that fills on hover
- Add "Book a consult" button + popup (front-end only)
- Add "Checking Is Slow And Expensive" solution page
- Add the Unchecked AI-Written Code solutions page
- Add Solutions section and the Seniors Are The Bottleneck page
- build: install dependencies from uv.lock instead of resolving pyproject

## [0.7.2] - 2026-07-31

- build: pin mcp==1.27.0 so the MCP server still imports
- fix(mcp): recycle the DB connection used to resolve bearer tokens
- fix(mcp): serve the transport statelessly so multi-worker deploys work
- Revert "feat: GitHub App platform connections + Add Connection wizard ([#69](https://github.com/praktical-dev/gitgrit/pull/69))"
- Revert "chore: keep infra/deploy details out of the public repo"
- chore: keep infra/deploy details out of the public repo
- feat: GitHub App platform connections + Add Connection wizard ([#69](https://github.com/praktical-dev/gitgrit/pull/69))
- docs: add GitGrit compliance badge to README (dogfooding) ([#68](https://github.com/praktical-dev/gitgrit/pull/68))

## [0.7.1] - 2026-07-18

- fix: pin litellm==1.88.1 to avoid fastapi ModuleNotFoundError ([#67](https://github.com/praktical-dev/gitgrit/pull/67))

## [0.7.0] - 2026-06-10

- fix: drop dagre.min.js sourcemap comment that breaks collectstatic ([#66](https://github.com/praktical-dev/gitgrit/pull/66))
- Workspace architecture dashboard + event-driven graph-generation worker ([#65](https://github.com/praktical-dev/gitgrit/pull/65))
- fix: stop leaking connection token into HTML and repair Edit Token button ([#64](https://github.com/praktical-dev/gitgrit/pull/64))
- fix: set GH_REPO in airgap-release so gh can find the repo ([#63](https://github.com/praktical-dev/gitgrit/pull/63))
- LLM-based policies: BYO-model agentic evaluation + execution logging ([#62](https://github.com/praktical-dev/gitgrit/pull/62))

## [0.6.0] - 2026-06-06

- docs: make README concise and standards-focused ([#61](https://github.com/praktical-dev/gitgrit/pull/61))
- chore(license): switch from AGPL v3 to MIT ([#60](https://github.com/praktical-dev/gitgrit/pull/60))
- docs(site): remove pricing section from landing page ([#59](https://github.com/praktical-dev/gitgrit/pull/59))
- feat(airgap): closed-network deployment support
- feat(sandbox): closed-network parameters for sandbox runner ([#55](https://github.com/praktical-dev/gitgrit/pull/55))
- docs(site): replace hero screenshots with onboarding video ([#58](https://github.com/praktical-dev/gitgrit/pull/58))
- feat(auth): per-provider social auth toggles ([#54](https://github.com/praktical-dev/gitgrit/pull/54))
- feat(feedback): hide context block from submitter, keep collecting data
- feat(feedback): add FeedbackReport model + wire modal into base.html
- feat(feedback): wire model into admin, urls, base template, modal, tests
- feat(feedback): add floating in-app feedback bubble
- docs: add staging.gitgrit.dev preview site ([#46](https://github.com/praktical-dev/gitgrit/pull/46))

## [0.5.0] - 2026-05-09

- feat(footer): show running version (commit SHA or tag) with GitHub link ([#45](https://github.com/praktical-dev/gitgrit/pull/45))
- feat(marketplace): add Agentic Standards pack + ProjectContext file-history API ([#44](https://github.com/praktical-dev/gitgrit/pull/44))
- fix(deploy): inject GITGRIT_ENCRYPTION_KEY into the app container ([#43](https://github.com/praktical-dev/gitgrit/pull/43))
- feat(security): encrypt OAuth tokens at rest + verify webhook signatures ([#40](https://github.com/praktical-dev/gitgrit/pull/40))
- test(plugin): pin TestEnforceCheckEmitsReminder fixtures to v2 schema ([#39](https://github.com/praktical-dev/gitgrit/pull/39))
- docs: add open-source repo hygiene — README, CONTRIBUTING, CoC ([#38](https://github.com/praktical-dev/gitgrit/pull/38))
- feat(site): legal pages on MkDocs + structured 4-column footer ([#37](https://github.com/praktical-dev/gitgrit/pull/37))
- fix(site): pin docs nav tabs row under header ([#36](https://github.com/praktical-dev/gitgrit/pull/36))
- fix(mcp): allow public Host header through DNS rebinding check ([#35](https://github.com/praktical-dev/gitgrit/pull/35))
- chore: drop /mcp trailing slash and polish plugin install flow
- feat: drop Postgres accessory, expect external DB_HOST per env
- revert: remove awslogs log driver from deploy.yml
- feat: configure awslogs log driver for web container
- feat: add Claude Code plugin with project-aware policy enforcement
- feat: add API tokens and MCP server
- feat: update landing site design tokens and hero section styling
- @tzuf-svg has signed the CLA in kfirzvi-com/gitgrit#26
- feat: update theme, fonts, navbar active states, and loading screen bg
- feat: replace gitgrit text with logo in badge and navbar; remove loading screen box
- feat: replace navbar text with SVG logo
- fix: eliminate loading screen stutter on fast connections
- feat: add loading screen with 150ms threshold and 1s minimum display
- Creating file for storing CLA Signatures

## [0.4.0] - 2026-04-08

- add 15 marketplace policies across 5 new packs, fix seed versioning

## [0.3.0] - 2026-04-08

- implement GitLab sandbox provider, update token help, add poe tasks
- add AGPL-3.0 license and CLA Assistant workflow

## [0.2.0] - 2026-04-08

- expose PostgreSQL port for CI-driven migrations
- update landing page to DX-first messaging and add pricing, open source, roadmap sections
- fix: merge conflicting migrations (marketplace + project_owner)
- feat: make project name and description read-only
- fix: profile connect/disconnect redirects and GitLab OAuth config
- feat: add GitLab OAuth env vars to Kamal config
- feat: add Edit Project page, move owner editing out of inline HTMX
- refactor: clean up owner field — consolidate migrations and DRY views
- fix: disable navigation.instant to prevent style leaking
- fix: skip app build/deploy when only site/ changes
- fix: correct build command in site README
- refactor: replace owner FK with free-text CharField on Project
- feat: trigger docs deploy when site/ changes on main
- feat: add owner field to Project model with admin-only reassignment
- feat: add landing page and docs site with MkDocs Material
- feat: add compliance badge, get_file_content API, and badge policy
- feat: add profile settings page and identity resolver
- feat: add policy versioning with history, detail view, and revert
- feat: add policies marketplace with packs, install, and update tracking
- feat: replace dashboard overview with developer-focused layout
- fix: strip sourcemap reference from vendored chart.js
- feat: add analytics dashboard with demo mode
- feat: add policy labels for categorization and filtering
- feat: add branch and language filters to policy criteria
- chore: update GitHub Actions to latest versions
- feat: add policy test cases with sandbox execution
- feat: add syntax highlighting to policy detail view
- feat: add CodeMirror policy editor with ProjectContext autocomplete
- feat: add stack selection when creating a new project
- feat: add manual policy trigger on project detail page
- feat: responsive navbar and fix text overflow across templates
- fix: install dev dependencies in CI pipeline
- feat: add cascade warning modal when deleting a platform connection
- feat: add ability to view and edit platform connection tokens

## [0.1.0] - 2026-03-29

- docs: update CLAUDE.md with CI/CD and deployment details
- fix: add docker buildx setup for GHA cache support
- perf: add Docker build caching to publish workflow
- fix: add service label to Docker image for Kamal compatibility
- fix: use full SHA for GHCR image tags
- fix: use full GHCR image path in deploy config
- fix: use kfirzvi-com org for GHCR image path
- feat: add CI/CD pipelines with GHCR and deploy triggers
- docs: add SECRET_KEY generation command to deploy template
- fix: docker-setup hook SSHes into servers instead of running locally
- feat: add pytest test suite for API routes with testcontainers
- feat: auto-fill display name for new connections
- feat: guide admins to configure git platform connections
- fix: use full kamal path in post-deploy hook
- fix: bind-mount resolv.conf for gVisor DNS on custom network
- Revert "fix: use default bridge network for sandbox containers"
- fix: use default bridge network for sandbox containers
- fix: shared tmp dir for sandbox containers and auto-build sandbox image
- fix: remove redundant Docker HEALTHCHECK
- fix: lazy-init SandboxRunner and mount Docker socket for webhooks
- fix: add SECURE_PROXY_SSL_HEADER and Kamal deploy hooks
- feat: rename to GitGrit, restructure repo, and add Kamal deployment
- fix: force Google account picker on OAuth login
- feat: register webhooks on project creation and show status in UI
- feat: implement GitHub provider for sandbox policy execution
- feat: wire webhook execution pipeline with tenant-aware policies and result persistence
- feat: add stacks and policies with CRUD, code editor, and HTMX toggle
- feat: add projects with platform connections, API-based repo search, and onboarding wizard
- feat: add multi-tenancy with tenant switching, membership roles, and auto-provisioning
- feat: add auth (OAuth via allauth), custom User model, and base frontend
- docs: replace copilot-instructions with CLAUDE.md
- refactor: reorganize app/ into DDD layered architecture
- feat: add webhook ingestion, event parsing, and provider SDK
- feat: add policy runner POC with sandboxed container execution
- docs: add project copilot instructions
- Add Django backend structure and configuration files
- Remove use of k8s and docker to simplify setup and over-complication ([#7](https://github.com/praktical-dev/gitgrit/pull/7))
- Feature/backend-first-test ([#5](https://github.com/praktical-dev/gitgrit/pull/5))
- Removed old policies directory from backend.
- Remove Redis integration and related configurations from backend and documentation
- Expand README with detailed use cases, and moved quickstart guide up for greater visibility.
- Update .gitignore and expand README with example policies
- Add initial project structure with assets, policies, and migrations

[Unreleased]: https://github.com/praktical-dev/gitgrit/compare/v0.31.1...HEAD
[0.31.1]: https://github.com/praktical-dev/gitgrit/compare/v0.31.0...v0.31.1
[0.31.0]: https://github.com/praktical-dev/gitgrit/compare/v0.30.0...v0.31.0
[0.30.0]: https://github.com/praktical-dev/gitgrit/compare/v0.29.0...v0.30.0
[0.29.0]: https://github.com/praktical-dev/gitgrit/compare/v0.28.3...v0.29.0
[0.28.3]: https://github.com/praktical-dev/gitgrit/compare/v0.28.2...v0.28.3
[0.28.2]: https://github.com/praktical-dev/gitgrit/compare/v0.28.1...v0.28.2
[0.28.1]: https://github.com/praktical-dev/gitgrit/compare/v0.28.0...v0.28.1
[0.28.0]: https://github.com/praktical-dev/gitgrit/compare/v0.27.7...v0.28.0
[0.27.7]: https://github.com/praktical-dev/gitgrit/compare/v0.27.6...v0.27.7
[0.27.6]: https://github.com/praktical-dev/gitgrit/compare/v0.27.5...v0.27.6
[0.27.5]: https://github.com/praktical-dev/gitgrit/compare/v0.27.4...v0.27.5
[0.27.4]: https://github.com/praktical-dev/gitgrit/compare/v0.27.3...v0.27.4
[0.27.3]: https://github.com/praktical-dev/gitgrit/compare/v0.27.2...v0.27.3
[0.27.2]: https://github.com/praktical-dev/gitgrit/compare/v0.27.1...v0.27.2
[0.27.1]: https://github.com/praktical-dev/gitgrit/compare/v0.27.0...v0.27.1
[0.27.0]: https://github.com/praktical-dev/gitgrit/compare/v0.26.0...v0.27.0
[0.26.0]: https://github.com/praktical-dev/gitgrit/compare/v0.25.0...v0.26.0
[0.25.0]: https://github.com/praktical-dev/gitgrit/compare/v0.24.0...v0.25.0
[0.24.0]: https://github.com/praktical-dev/gitgrit/compare/v0.23.0...v0.24.0
[0.23.0]: https://github.com/praktical-dev/gitgrit/compare/v0.22.0...v0.23.0
[0.22.0]: https://github.com/praktical-dev/gitgrit/compare/v0.21.1...v0.22.0
[0.21.1]: https://github.com/praktical-dev/gitgrit/compare/v0.21.0...v0.21.1
[0.21.0]: https://github.com/praktical-dev/gitgrit/compare/v0.20.5...v0.21.0
[0.20.5]: https://github.com/praktical-dev/gitgrit/compare/v0.20.4...v0.20.5
[0.20.4]: https://github.com/praktical-dev/gitgrit/compare/v0.20.3...v0.20.4
[0.20.3]: https://github.com/praktical-dev/gitgrit/compare/v0.20.2...v0.20.3
[0.20.2]: https://github.com/praktical-dev/gitgrit/compare/v0.20.1...v0.20.2
[0.20.1]: https://github.com/praktical-dev/gitgrit/compare/v0.20.0...v0.20.1
[0.20.0]: https://github.com/praktical-dev/gitgrit/compare/v0.19.1...v0.20.0
[0.19.1]: https://github.com/praktical-dev/gitgrit/compare/v0.19.0...v0.19.1
[0.19.0]: https://github.com/praktical-dev/gitgrit/compare/v0.18.4...v0.19.0
[0.18.4]: https://github.com/praktical-dev/gitgrit/compare/v0.18.3...v0.18.4
[0.18.3]: https://github.com/praktical-dev/gitgrit/compare/v0.18.2...v0.18.3
[0.18.2]: https://github.com/praktical-dev/gitgrit/compare/v0.18.1...v0.18.2
[0.18.1]: https://github.com/praktical-dev/gitgrit/compare/v0.18.0...v0.18.1
[0.18.0]: https://github.com/praktical-dev/gitgrit/compare/v0.17.0...v0.18.0
[0.17.0]: https://github.com/praktical-dev/gitgrit/compare/v0.16.1...v0.17.0
[0.16.1]: https://github.com/praktical-dev/gitgrit/compare/v0.16.0...v0.16.1
[0.16.0]: https://github.com/praktical-dev/gitgrit/compare/v0.15.0...v0.16.0
[0.15.0]: https://github.com/praktical-dev/gitgrit/compare/v0.14.0...v0.15.0
[0.14.0]: https://github.com/praktical-dev/gitgrit/compare/v0.13.2...v0.14.0
[0.13.2]: https://github.com/praktical-dev/gitgrit/compare/v0.13.1...v0.13.2
[0.13.1]: https://github.com/praktical-dev/gitgrit/compare/v0.13.0...v0.13.1
[0.13.0]: https://github.com/praktical-dev/gitgrit/compare/v0.12.3...v0.13.0
[0.12.3]: https://github.com/praktical-dev/gitgrit/compare/v0.12.2...v0.12.3
[0.12.2]: https://github.com/praktical-dev/gitgrit/compare/v0.12.1...v0.12.2
[0.12.1]: https://github.com/praktical-dev/gitgrit/compare/v0.12.0...v0.12.1
[0.12.0]: https://github.com/praktical-dev/gitgrit/compare/v0.11.1...v0.12.0
[0.11.1]: https://github.com/praktical-dev/gitgrit/compare/v0.11.0...v0.11.1
[0.11.0]: https://github.com/praktical-dev/gitgrit/compare/v0.9.2...v0.11.0
[0.9.2]: https://github.com/praktical-dev/gitgrit/compare/v0.9.1...v0.9.2
[0.9.1]: https://github.com/praktical-dev/gitgrit/compare/v0.9.0...v0.9.1
[0.9.0]: https://github.com/praktical-dev/gitgrit/compare/v0.8.1...v0.9.0
[0.8.1]: https://github.com/praktical-dev/gitgrit/compare/v0.8.0...v0.8.1
[0.8.0]: https://github.com/praktical-dev/gitgrit/compare/v0.7.2...v0.8.0
[0.7.2]: https://github.com/praktical-dev/gitgrit/compare/v0.7.1...v0.7.2
[0.7.1]: https://github.com/praktical-dev/gitgrit/compare/v0.7.0...v0.7.1
[0.7.0]: https://github.com/praktical-dev/gitgrit/compare/v0.6.0...v0.7.0
[0.6.0]: https://github.com/praktical-dev/gitgrit/compare/v0.5.0...v0.6.0
[0.5.0]: https://github.com/praktical-dev/gitgrit/compare/v0.4.0...v0.5.0
[0.4.0]: https://github.com/praktical-dev/gitgrit/compare/v0.3.0...v0.4.0
[0.3.0]: https://github.com/praktical-dev/gitgrit/compare/v0.2.0...v0.3.0
[0.2.0]: https://github.com/praktical-dev/gitgrit/compare/v0.1.0...v0.2.0
[0.1.0]: https://github.com/praktical-dev/gitgrit/releases/tag/v0.1.0
