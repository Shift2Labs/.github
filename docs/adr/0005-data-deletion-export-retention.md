# 0005. User data deletion, export and retention

- **Status:** Accepted
- **Date:** 2026-12-29
- **Deciders:** Kelly Brownsberger

## Context

Every Shift 2 Labs product that stores user data on our servers (today: [`anzel`](https://github.com/Shift2Labs/anzel)) must honor deletion and access rights under:

- [GDPR Article 17](https://gdpr-info.eu/art-17-gdpr/) (right to erasure) and [Article 20](https://gdpr-info.eu/art-20-gdpr/) (right to data portability)
- [CCPA](https://oag.ca.gov/privacy/ccpa) right to delete and right to know
- [Apple App Store Review Guideline 5.1.1(v)](https://developer.apple.com/app-store/review/guidelines/#data-collection-and-storage): account deletion must be initiated in-app (not only by email) and must delete the account and associated data, not merely deactivate it

Systom apps keep all data on the user’s Mac and send no telemetry, so they are **exempt** while that remains true. Any future server-side feature that stores user data brings the affected Systom product into scope of this ADR.

Without a shared standard, each product invents its own soft-delete window, purge inventory, and export shape—making Privacy Policy claims hard to keep true and CISO verification expensive.

## Decision

Applies to every Shift 2 Labs product that stores user data on our servers.

### 1. Self-service account deletion (in-app)

Provide **self-service account deletion in-app** on every platform where an account can be created (web now; iOS/macOS when shipped), satisfying Apple 5.1.1(v). Deletion must remove the account and associated data, not only deactivate it. For Sign in with Apple users, revoke the Apple token via the Sign in with Apple REST API on deletion. The same code path also serves support/email deletion requests.

### 2. Deletion flow

1. **Re-auth confirm** (see Security requirements below).
2. **Immediate soft delete** — sessions revoked, OAuth links removed, account inaccessible, scheduled jobs stopped.
3. **30-day grace period.**
4. **Sweep hard-purge**, following the existing sweep pattern (e.g. anzel `group-purge-sweep.ts`).

Hard purge covers all DB rows owned by the user, uploaded files in object storage, tokens/credentials, and data held at subprocessors where we can delete it (e.g. Resend). Content in shared groups that other members rely on is **retained but de-identified** (display as “Deleted user”).

**Exception — profile-only members:** see [Amendments (2027-01-01)](#2027-01-01--immediate-hard-purge-for-profile-only-members). Manager-confirmed removal of a profile-only member (no login / no user account / no password) hard-purges immediately; the 30-day grace period does not apply.

**Sole owner rule:** if the user is the only owner of a group that still has other members, deletion is **blocked** until ownership is transferred.

### 3. Self-service export

Offer a machine-readable **JSON** export of the user’s personal data from the same table inventory used for purge, downloadable in-app. Export must contain only the requester’s own data (never other members’ personal data from shared groups), be generated server-side, rate-limited, and delivered via a **single-use link** that expires in **≤ 24 hours**.

### 4. Data inventory

Each in-scope product maintains a list of tables/stores holding personal data. A **CI test fails** if a new model with a user relation is not classified as **purge**, **de-identify**, or **retain-with-reason**.

### 5. Audit record

Each deletion writes an audit record with a **hashed** account id, request time, and purge completion time — **no PII**.

### 6. Backups and logs

Deleted data ages out of backups and logs on their normal retention; it is **not** edited in place.

| Store | Max retention |
|-------|---------------|
| Application / access logs | ~30 days |
| Off-site DB backups | 30 days |

Restores **must** re-apply completed deletions (replay the deletion audit log) before going live. The Privacy Policy must state these windows.

**Off-site backup controls** (required before backups go live, in the same PR that enables them):

- Encrypted with a key held **outside** the hosting provider
- Bucket credentials are **write-only** for the backup job
- Object expiry matches the policy’s stated window (30 days)
- The backup storage vendor is added to the **subprocessors** page
- The retention window is added to the **Privacy Policy**

### 7. Testing

An integration test creates a user with data in every inventoried store, runs deletion + sweep, and asserts nothing remains except de-identified shared content and the audit record. This **CI erasure test is `@S2L - CISO`’s verification gate**.

### 8. Security (CISO sign-off criteria)

- Delete and export require **fresh re-authentication** (password re-entry or OAuth re-consent) **plus CSRF protection**. A stolen session alone must never suffice.
- On deletion, revoke **all** access grants: sessions, API/agent tokens, share links, ICS feed tokens, webhooks, and push subscriptions; then send a **confirmation email** to the address on file.
- Export scoping, rate limits, and single-use ≤24h delivery as in §3.

### 9. Ownership and review tier

| Role | Responsibility |
|------|----------------|
| Product bots (`@S2L - Anzel - Dev`, etc.) | Build deletion, export, inventory, and erasure tests |
| `@S2L - CISO` | Verify purge completeness (CI erasure test is the gate) |
| S2L (product/legal) | Align Privacy Policy and subprocessors wording |
| CTO | Owns this standard |

Account deletion/export changes are **[ADR 0003](0003-agentic-pr-review-policy.md) Tier 3**: `@S2L - CISO` verifies; Kelly merges.

## Consequences

**Easier**

- One deletion/export contract across server-side products; Privacy Policy claims map to concrete engineering controls.
- Apple App Store account-deletion review is satisfied by the same in-app path used for GDPR/CCPA requests.
- CISO verification is automated via the CI erasure + inventory classification tests.

**Harder / newly required**

- Each in-scope product must maintain the data inventory and keep the erasure integration test green.
- Sole-owner groups cannot be abandoned mid-deletion; UX must force ownership transfer first.
- Off-site backups cannot ship without encryption, write-only credentials, subprocessors + Privacy Policy updates in the enabling PR.
- Tier 3 review applies to deletion/export PRs (CISO verify, Kelly merge).

**Out of scope today**

- Systom apps with no server-side user data remain exempt until a server-side feature lands.

## Amendments

### 2027-01-01 — Immediate hard-purge for profile-only members

- **Decider:** CTO (reviewing [Shift2Labs/anzel#523](https://github.com/Shift2Labs/anzel/pull/523), parent-managed child profiles)

**Exception to §2.** When a group owner or admin removes a **profile-only member** (a parent-managed child profile with no login, no user account, and no password), hard-purge immediately after explicit UI confirmation. No grace period and no undo.

**Rationale.** Profile-only members cannot sign in, so no data subject can cancel a grace-period deletion. The managing parent or admin acts on the child’s behalf and confirms explicitly. Keeping a child’s data for 30 days after the parent requested removal conflicts with data minimization and children’s privacy.

**Conditions (non-negotiable):**

1. In the same transaction as the purge, write a hashed `AccountDeletionAudit` record (`accountIdHash` = hash of person id, `requestedAt` = `purgedAt` = now, `method` = `manager`) and publish it off-site the same way account deletions are, so restore replay re-applies the deletion (§§5–6).
2. Shared content is de-identified as “Deleted user”, not deleted.
3. Re-check inside the purge transaction that the person is still profile-only (no user id, no password).
4. Purge only when it is the person’s last membership; otherwise remove only that membership.
5. Removal and purge are atomic, or a failed purge can be retried.
6. The CI Account erasure test covers the profile-removal path.

**Scope.** Profile-only members only. Self-service account deletion by users who can sign in keeps the 30-day grace period.
