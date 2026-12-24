# AUD-001: Audit of the web app (docs/) and its contract with the Python backend

Author: Orchestrator · Created: 2026-12-20 · Status: DONE (audit report delivered; findings triaged in INT-001/TASK.md) · Parent: INT-001

Read-only audit by the `reviewer` of `main` at `0f1b6f4`: web app `docs/index.html`, `docs/js/**`,
`docs/sw.js`, `docs/manifest.json`, `firestore.rules`, `docs/tests/logic.test.mjs`, and the generated
contract files `docs/js/model/model_a.js` / `docs/js/model/dyna_q_prior.json` against
`scripts/export_web_model.py`, `scripts/pretrain_web_agent.py`, `backend/**`. Output: findings with
evidence and reproduction in `REVIEW.md`; fixes are made by the `developer` under INT-001.
Owner git restrictions of INT-001 apply (read-only git only). Approvals: see INT-001/TASK.md.
