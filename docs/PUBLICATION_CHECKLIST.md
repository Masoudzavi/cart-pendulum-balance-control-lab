# Publication checklist

State on 30 December 2026, version 1.0.0. The repository is pushed to a private GitHub repository; nothing is published.

## Blockers: each needs your decision or an action that has not been authorised

- [x] Licences chosen and added: MIT for code, CC BY 4.0 for text, figures and data (`licensing/LICENSING.md`).
- [ ] **Right to publish a rebuild** of the 2025 coursework study. Confirm that no course or university
      rule forbids it.
- [x] Private push and hosted CI: green on Linux and Windows, Python 3.11 and 3.12,
      Edge and Firefox.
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
- [x] Release candidate 3: second-review findings corrected (`review/RC3_CORRECTIVE_REPORT.md`).
- [x] Version 1.0.0 prepared: full local verification, internal links of all 28 pages, privacy scan.
- [x] The author's approval to merge `corrective/1.0.0rc3` into `main` (30 December 2026).
