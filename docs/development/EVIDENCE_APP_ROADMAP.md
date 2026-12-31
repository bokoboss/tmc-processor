# TMC application roadmap and architecture review · 2026-12-30

## Scope and baseline

- Design and documentation only for the proposed local and hosted application, migration sequence, and consistent A1 diagrams. The follow-up request added a durable checklist of design agreements and acceptance conditions.
- Repository `bokoboss/tmc-processor`, `main` at `d5f6e40cdc7d9cfcb72b68ba412a478c60a0b3c5`, aligned with the local remote-tracking branch and GitHub main during review. No issue or PR created. No new commit, CI run, deployment, or release.
- Read [Project Profile](../../PROJECT_PROFILE.md), inspected the implementation and reviewed the installed engineering-development-workflow v1.4.1 routing policy at `3547ae260feacf8fc9a102b2abfdb13881e36dab`. One existing GPT-6 session, no workers or model overrides. The initial print proof exposed an overflowing footer on page four. Adjusted spacing and repeated layout and rendering checks.
- Preserve existing untracked report design, report evidence, illustrations and Issue 42 investigation. No edits to the application, legacy designs, governance, samples, calculations, templates or packaging.

## Files

- [README entry](../../README.md) links to the [roadmap](../ROADMAP.md). Its checkboxes are for future acceptance of the new application.
- [Architecture proposal](../APP_ARCHITECTURE.md) records the boundaries between user interface, existing services, state, jobs, report rendering, and deployment options.
- [A1 geometry reference](../architecture/a1-short-arrows.png) illustrates four synthetic layouts with the new short-arrow convention. It contains no site observations.
- This evidence record. The local review packet and its generation tools are under ignored `outputs/tmc-architecture-plan/`. Keep them local since the packet also refers to historical project measurements.

## Verification

| Gate | Command or method | Result |
|---|---|---|
| Existing workflow coverage | `python -m pytest -q tests/test_workflow_contract.py tests/test_workflow_contract_adapter.py tests/test_workflow_state.py tests/test_application_services.py --basetemp=outputs/tmc-architecture-plan/work/pytest-contracts` | 71 passed in the repository environment. These tests cover existing code. |
| Reuse of existing calculations | `python -X utf8 outputs/tmc-architecture-plan/work/probe.py` with the public synthetic four-leg demo and its mapping | Blocked imports of Streamlit and the legacy UI. Read four sheets, analyzed 2,304 records across 12 hours, retained suggested Peak status and checked seven revision transitions. |
| Interaction and geometry | From the local packet's `work` directory, `node build.mjs` and `node render.mjs` in the existing design environment | Verified 20 displayed flows in the illustrated junction, 8 in the illustrated T, 4 on the section, and 4 through plus one or two return flows at the median opening. Checked transformed tip positions for every through arrow and entry and exit positions for nine return configurations. |
| Offline review and print | Headless Chromium at 390, 768, 1,024 and 1,366 pixels, `pdfinfo` and `pdftoppm -scale-to 865 -png` | No page script errors, network requests or horizontal page overflow. Reviewed all five A4 landscape planning pages, 841.92 × 594.96 pt each. The proposed traffic report itself remains one page. |
| Documentation and scope | `python -X utf8 outputs/tmc-architecture-plan/work/check_docs.py`, `git diff --check`, `git status --short --branch --untracked-files=all`, `git check-ignore` | Passed with 27 unique open items across five phases, 27 relative document links plus the README entry, matching figure bytes and ignored local outputs. The only tracked file edited is the README. |

The scripts in ignored output depend on prior local design materials and the local tooling environment. The product documentation and synthetic reference image stand on their own.

## Limits

This review did not run a full regression suite, process protected workbooks, test a live Office paste, confirm real-world Peak periods, or qualify a replacement runtime. No production performance improvement, deployment, data retention interval or hosting capacity has been established. Future changes affecting workflows, mapping, calculations or exports require their own implementation evidence and relevant regression checks. Review both the retained design decisions and the tentative engineering choices before implementation.
