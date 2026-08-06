# House of Arts test report

Tested on 6 August 2026 against local branch `main` at base commit `0590d61`, including the current uncommitted marketplace upgrade.

## Release decision

**Local demo: pass. Production release: hold.**

The core buyer and seller journeys work, all 56 regression tests pass, the database is healthy, dependency/static security/lint scans are clean, and the Python application has 97% statement coverage. Production should remain blocked until the default session secret and moderation credentials are configured; the four previously failing application behaviors are repaired.

## Environment

- macOS, local Flask development server at `http://127.0.0.1:5000`
- Python 3.14.2
- Flask 3.1.3, Flask-SQLAlchemy 3.1.1, Flask-WTF 1.3.0
- SQLAlchemy 2.0.51, OpenAI SDK 2.53.0, Pillow 12.3.0
- pytest 9.1.1
- SQLite local development database
- Desktop browser plus 768 × 1024 tablet and 390 × 844 mobile viewports

The real moderation provider was not called. Provider behavior is covered with deterministic mocked responses because no API key is configured and test artwork should not be sent to an external service without an explicit test account and dataset.

## Automated functional suite

Run:

```bash
python -m pytest -q -ra
```

Result: **56 passed, 0 failed, 0 expected failures** in 10.07 seconds. There are 56 collected cases.

| Area | What is covered | Result |
| --- | --- | --- |
| Public pages | Catalogue, buyer/seller login and registration pages | Pass |
| Registration | Role assignment, username normalization, password hashing, short/mismatched passwords, duplicate-user rollback | Pass |
| Authentication | Role-specific login, wrong password, POST-only logout, session clearing | Pass |
| Authorization | Anonymous protection, buyer/merchant separation, seller ownership on edit/delete, cart ownership | Pass |
| CSRF | POST without a valid token is rejected when protection is enabled | Pass |
| Catalogue | Search, category, price sorting, invalid sort, out-of-stock hiding | Pass |
| Listings | Valid create/edit/delete, numeric constraints, decoded image verification, extension/format matching, pixel and 5 MB limits, cart cascade | Pass |
| Cart | Add/increment, stock cap, totals, remove, missing item, merchant denial | Pass |
| Checkout | Empty cart, robust email syntax/normalization, invalid details, stock change, order snapshot, stock decrement, cart clearing | Pass |
| Orders | Persistence and buyer isolation | Pass |
| Moderation | New listing image/text, edited category/description/notes, missing-key fail-closed behavior, category flag, score threshold, allowed low score, stream rewind | Pass |

The four former expected failures are now required passing regression tests:

1. Malformed emails such as `@example.com`, single-label domains, and invalid domain labels are rejected; valid domains are normalized before storage.
2. Add-to-cart preserves same-origin filtered catalogue URLs but rejects external and cross-scheme redirect targets.
3. Pillow decodes each upload, verifies its dimensions and structure, and requires the bytes to match the declared JPG/PNG/GIF/WebP extension.
4. Edits screen the title, category, description, and notes before any database fields are changed; moderation outages fail closed.

## Coverage

Run:

```bash
python -m pytest \
  --cov=application --cov=db --cov=helpers --cov=models --cov=moderation \
  --cov-report=term-missing -q -ra
```

| Module | Coverage |
| --- | ---: |
| `application.py` | 97% |
| `db.py` | 100% |
| `helpers.py` | 100% |
| `models.py` | 95% |
| `moderation.py` | 91% |
| **Total** | **97%** |

Fourteen statements are not exercised. They are primarily alternate error/render paths and representation helpers. Coverage measures execution, not the absence of defects; the remaining findings below still apply.

## Live browser journeys

The live local site was exercised through its rendered DOM, forms, redirects, database writes, responsive breakpoints, and browser console.

| Journey | Evidence checked | Result |
| --- | --- | --- |
| Anonymous catalogue | Title, heading hierarchy, six cards, realistic artwork data, search, category filter, price sort | Pass |
| Search | `tidal` returned “Low Tide, St Ives” and “Tidal Memory” | Pass |
| Buyer sign-in/session | Buyer navigation and zero-item bag rendered for `demobuyer` | Pass |
| Add to bag | “Bauhaus After Dark” added; bag changed from 0 to 1 | Pass |
| Cart | Item, quantity, unit price, £95.00 total, checkout link | Pass |
| Checkout validation | Invalid browser email stayed on checkout and reported native validation | Pass |
| Place order | Order stored, stock reduced, bag cleared, £95.00 confirmation rendered | Pass |
| Order history | Order number, artwork, and total visible only to the buyer | Pass |
| Seller sign-in | `demoartist` opened its studio and saw only its “Tidal Memory” listing | Pass |
| Cross-role access | Merchant request to `/cart` returned the custom 403 page | Pass |
| Mobile, 390 × 844 | Hero, six cards, images and expandable menu rendered without horizontal overflow | Pass |
| Tablet, 768 × 1024 | Six cards and menu rendered without horizontal overflow | Pass |
| Assets/console | No broken catalogue images and no browser console errors | Pass |
| Repaired cart redirect | Adding from a filtered Screen print page retained the same-origin category and sort URL | Pass |
| Repaired edit moderation | With the provider key absent, a seller edit was rejected, the listing stayed unchanged, and the UI showed the fail-closed message | Pass |

The E2E order was created only in the ignored local demo database and was removed after verification; demo stock was restored.

## Accessibility smoke checks

Automated DOM checks found:

- `lang="en"`, a non-empty page title, and one `h1` on the catalogue
- no duplicate element IDs
- no missing `alt` attributes on the seven homepage images
- no unlabeled catalogue inputs or selects
- a keyboard-focusable native `details`/`summary` mobile menu
- no horizontal overflow at the tested mobile and tablet widths

This is a semantic smoke check, not WCAG certification. A release audit should still include keyboard-only journeys, screen-reader testing, focus visibility, zoom/reflow at 200–400%, and measured colour contrast.

## Security, dependency, and quality checks

| Check | Command | Result |
| --- | --- | --- |
| Known dependency vulnerabilities | `pip-audit -r requirements.txt` | No known vulnerabilities found |
| Python security patterns | `bandit -q -r application.py db.py helpers.py models.py moderation.py seed_demo.py` | Pass; no findings |
| Secret/key-material filename and content scan | `git ls-files` plus signature scan outside `.venv` and `instance` | No tracked secret files or detected private key/API key material |
| Bytecode compilation | `python -m compileall -q ...` | Pass |
| Patch whitespace | `git diff --check` | Pass |
| Lint | `ruff check .` | Pass; all earlier findings fixed |
| SQLite integrity | `PRAGMA integrity_check` | `ok` |
| SQLite foreign keys | `PRAGMA foreign_key_check` | No violations |

CSRF protection and password hashing pass. The application response itself does not set CSP, HSTS, X-Content-Type-Options, X-Frame-Options, Referrer-Policy, or Permissions-Policy headers. Session cookies are HttpOnly, but are not marked Secure and have no explicit SameSite policy in the tested local configuration. A production reverse proxy may supply some headers, but that must be verified in the deployed environment.

## Performance smoke check

Fifty in-process catalogue GET requests against the seeded SQLite database produced:

- mean: 1.67 ms
- p95: 1.75 ms
- maximum: 18.27 ms

This excludes browser networking, template asset transfer, TLS, a production database, and concurrent users. The six displayed artwork JPEGs total about 2.3 MB, so responsive image variants and WebP/AVIF delivery are recommended before a public launch.

## Remaining findings and recommended priority

| ID | Priority | Finding | Release action |
| --- | --- | --- | --- |
| HOA-001 | Critical | The running configuration uses the known fallback `dev-only-change-me` session secret. | Require a strong `SECRET_KEY` at startup outside testing/development. |
| HOA-002 | High | Moderation is enabled but `OPENAI_API_KEY` is absent, so every new seller upload fails closed. | Configure a server-side key and run a controlled provider integration test. |
| HOA-006 | Medium | App-level security headers and production cookie flags are absent. | Add headers/cookie settings or enforce and verify them at the deployment edge. |
| HOA-007 | Medium | Checkout stock updates are not protected by an explicit row lock or atomic conditional update. | Add a concurrency test against the production database and make inventory decrement atomic. |
| HOA-008 | Medium | No login/upload rate limiting is present. | Add per-IP/account limits and provider-budget protection. |
| HOA-010 | Low | Anonymous `/home` redirects to buyer login instead of seller login. | Make role guards choose the matching account portal. |
| HOA-011 | Low | The search placeholder suggests “coastal”, but the seeded copy yields no match for it. | Align the placeholder and catalogue keywords. |

### Resolved in this repair pass

| ID | Resolution |
| --- | --- |
| HOA-003 | All editable listing text is moderated before assignment or commit. |
| HOA-004 | Upload bytes are decoded and verified, extension/format mismatches are rejected, and oversized pixel dimensions fail closed. |
| HOA-005 | Redirects are restricted to the current scheme and host. |
| HOA-009 | Server-side address parsing rejects malformed inputs and normalizes valid domains. |
| HOA-012 | Ruff now reports `All checks passed!`. |

Additional production work not certified by this run: database migrations, payment processing, email delivery, backup/restore, object storage, malware scanning, observability, privacy/retention controls, and sustained concurrent-load testing.

## Reproducing all checks

```bash
python -m pip install -r requirements-dev.txt
python -m pytest -q -ra
python -m pytest --cov=application --cov=db --cov=helpers --cov=models --cov=moderation --cov-report=term-missing -q -ra
ruff check .
bandit -q -r application.py db.py helpers.py models.py moderation.py seed_demo.py
pip-audit -r requirements.txt
python -m compileall -q application.py db.py helpers.py models.py moderation.py seed_demo.py tests
git diff --check
```

Run the browser matrix against a fresh seeded database:

```bash
python seed_demo.py
flask --app application run
```

Then use the documented demo accounts from the README. Never point destructive or order-creation tests at production data.
