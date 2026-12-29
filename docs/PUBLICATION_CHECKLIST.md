# Publication checklist

State on 28 December 2026. Nothing has been pushed or published; the repository has no remote.

## Blockers: each needs your decision or an action that has not been authorised

- [ ] **Licence.** Confirm or change the proposal in `licensing/PROPOSAL.md`, then add `LICENSE` files.
- [ ] **Right to publish a rebuild** of the 2025 coursework study. Confirm that no course or university
      rule forbids it.
- [ ] **Private push and hosted CI.** The workflow is valid locally but has never run; Linux is untested.
- [ ] **Identifier-scan secret** (`STUDENT_ID_PATTERN`) in the repository settings, if you want CI to scan.
      Without it the test is reported as skipped.
- [ ] **Your own read-through** of the site, lessons and reports.

## Recommended before publication

- [ ] Open the site on a real phone and hold the push buttons.
- [ ] Try it with a screen reader, and in Safari if available.
- [ ] Ask one person who is new to the subject to work through lessons 1 to 6.

## Only after separate approval

- [ ] Make the repository public; enable Pages (needs a Pages workflow or setting, not yet created).
- [ ] Add the live link to the README, tag a release, update the profile.

## Done

- [x] Original study year 2025, verified from the source files and confirmed by the author.
- [x] No private file, identifier, personal address or machine path in the working tree or history
      (see the release report).
- [x] README image captured from the site itself.
- [x] Third-party licence texts included (`THIRD_PARTY.md`).
- [x] Release candidate 2: lesson contracts, stronger data verification, standalone checks.
