# ClariX — Architecture & Integration Guide

## 1. Repository Structure
```
Customer communication/
├── frontend/                  # React + JS + Tailwind CSS + Hooks + Context API + Recharts + Axios
│   ├── src/
│   │   ├── components/common/ # Reusable animated UI primitives, IntentReceiptCard, WorkflowTracker
│   │   ├── components/layout/ # Collapsible Sidebar + TopBar with notification popover
│   │   ├── context/           # AuthContext & ClariXContext (central state management)
│   │   ├── data/              # Clearly labelled temporary mock data & deterministic demo rules
│   │   ├── services/api.js    # Axios HTTP client ready for Flask REST API connection
│   │   └── portals/           # AuthPage, CustomerPortal, CompanyPortal, AdminDashboard
├── analytics/                 # Python + Pandas + NumPy + SQL decision analytics module
│   ├── schema.sql
│   ├── clarix_analytics.py
│   └── requirements.txt
└── docs/                      # Architecture, Design System & PowerPoint pitch deck outline
```

## 2. Core 9-Step ClariX Workflow
1. Customer submits request (English / Tanglish / Hinglish).
2. ClariX generates structured **Customer Intent Receipt** (requested vs rejected actions, destination, constraints).
3. Customer confirms or corrects the receipt (locking it as the source of truth).
4. Company agent proposes an action.
5. ClariX compares proposed action against confirmed receipt.
6. Conflict triggers **BLOCK** (Red), drift triggers **REVIEW** (Orange), ambiguity triggers **CLARIFY** (Blue), alignment triggers **APPROVE** (Green).
7. Agent reviews mismatch details inside the Company Portal.
8. Admin Dashboard logs mismatch analytics, root cause, and escalation event.
9. Final verification status is published across Customer, Company, and Admin portals.

## 3. Flask REST API Integration Contract Notes (Axios)
- **Important**: No backend routes are invented inside `frontend/src/services/api.js`.
- By default, `VITE_API_BASE_URL` is blank and the app runs transparently in **Temporary Mock Data Mode** (clearly labelled in the footer, TopBar, and Auth page).
- Once the backend team publishes their Flask REST API endpoints and Postman collection:
  1. Copy `frontend/.env.example` → `frontend/.env`.
  2. Set `VITE_API_BASE_URL=<your-flask-server-url>`.
  3. Map the adapter methods inside `frontend/src/services/api.js` to the exact agreed Flask routes.
  4. Test requests/responses with **Postman** before toggling live mode.
