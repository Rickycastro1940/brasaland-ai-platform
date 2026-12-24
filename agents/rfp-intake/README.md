# RFP Intake (Brasaland) — Part 1

Pipeline: [`data/pipelines/rfp_intake/`](../../data/pipelines/rfp_intake/).  
HTTP: [`services/rfp/`](../../services/rfp/) on the central API.  
UI: `/proposals` in the [back office](../../uis/backoffice/).  
Seeds: [`rfp-requests/brasaland/`](../../rfp-requests/brasaland/).

```bash
uv run python scripts/rfp_intake_smoke.py
uv run uvicorn api.app:app --reload --port 8000
```
