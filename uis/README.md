# `uis` folder

This folder contains **all projects with a user interface** for the cross-functional AI Engineering company project — for example: a public website, admin dashboard frontend, ecommerce UI, customer portals, Streamlit/Gradio app or other frontend-only tools.

The two main projects stored here are:

- **`website-classic`** — the public site production publishes (dish photos, menu, locations, Brasa Points, allergens, supplier application, EN/ES). See [`website-classic/README.md`](./website-classic/README.md).
- **`website`** — later Vite + React experiment (routes `/`, `/locations`, `/brasa-points`, `/join`). It is not the build Vercel serves. See [`website/README.md`](./website/README.md).
- **`backoffice`** — internal Brasaland Digital console (Vite + React). Public `/login` and `/register`; staff views (`/`, `/accessible`, `/incidents`, `/incidents/new`, `/incidents/summary`, `/account/profile`, `/account/change-password`) use a client layout guard (`ProtectedRoute` + `useRequireAuth`) that checks `localStorage` and `GET /auth/me`. `/accessible` shows live no-sales alerts for Felipe Guerrero. `/incidents` is the centralized incident manager. See [`backoffice/README.md`](./backoffice/README.md). Legacy static KPI HTML lives in `backoffice/legacy/`.

Also present:

- **`concierge/`** — guest page served by the central API at `GET /concierge/` (menu in COP and USD, allergens, conversational orders, voice clip with a text fallback). The page is static HTML, not a separate build. See [`docs/concierge.md`](../docs/concierge.md).

- **`portal/`** — Next.js App Router portal. Guest Brasa Points (`/points`) and staff sales by location in COP and USD (`/ops/sales`). See [`portal/README.md`](./portal/README.md).
- **`web/`** — incident-analysis HTML tool (not the public marketing site).
- **`advantage-ai/`** — static redesign of the separate Advantage AI Solutions site (`advantageaisolutions.pro`). Not a Brasaland surface. See [`advantage-ai/README.md`](./advantage-ai/README.md).

Organize `uis/` by **different concerns** — each subfolder covers a distinct area of the company (for example, public web vs internal operations) and includes its own technical and functional documentation.

- **Main purpose**: to centralize in a single place all frontend applications that support the company's use cases.
- **Recommendation**: document in this file (or in sub-READMEs) the applications you add, their objective, the technology used, and how to run them.

> _Estas instrucciones también están disponibles en [español](./README.es.md)._
