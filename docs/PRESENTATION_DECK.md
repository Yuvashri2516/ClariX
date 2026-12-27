# ClariX — Hackathon Presentation Deck Blueprint (PowerPoint / Canva)

> Ready-to-transfer slide-by-slide script for a 10-slide international hackathon pitch.

## Slide 1 — Title Slide
- **Title**: ClariX — Customer Communication Verification
- **Subtitle**: Stop costly refunds, wrong shipments & support mismatches before they happen.
- **Visual**: Dark navy/teal glassmorphic mockup of the ClariX Customer Intent Receipt.

## Slide 2 — The Real-World Problem
- Multilingual & casual support messages (e.g., Tanglish/Hinglish) get misread by automated macros.
- Agents accidentally trigger refunds when customers explicitly asked for replacements.
- Result: Lost revenue, frustrated customers, repeated tickets, and zero audit proof.

## Slide 3 — Our Breakthrough: Customer Intent Receipt
- Before any company executes an action, ClariX distills the request into a **locked receipt**:
  - **Requested Actions (Allowed)**
  - **Rejected Actions (Strictly Blocked)**
  - **Delivery Destination & Constraints**
- Customer taps **Confirm** or **Correct** in one click.

## Slide 4 — The Signature Demo Scenario (CLX-2041)
- Customer message: *"Enakku refund venam. Replacement mattum podhum. Office address ku deliver pannunga."*
- Agent proposes default **REFUND (₹4,299)**.
- ClariX compares against confirmed receipt → **BLOCK (Red, Risk 96/100)**.

## Slide 5 — Four Clear Decision Guardrails
- **APPROVE (Green)**: Verified alignment with confirmed receipt.
- **BLOCK (Red)**: Hard violation of a rejected action.
- **REVIEW (Orange)**: Partial drift requiring human escalation.
- **CLARIFY (Blue)**: Ambiguous intent or pending customer sign-off.

## Slide 6 — Three Unified Role-Based Portals
- **Customer Portal**: Submit request, confirm/correct receipt, track commitments & notifications.
- **Company Portal**: Queue management, mismatch comparator, human escalation & evidence vault.
- **Admin Dashboard**: Live KPIs, Recharts analytics, root cause insights, company performance & audit log.

## Slide 7 — Analytics & Root Cause Intelligence
- Powered by **Python, Pandas, NumPy & SQL** with **Recharts** visualizations.
- Tracks risk score distribution (mean, std, p95), decision mix, and top root causes (e.g., *Rejected Action Override*, *Address Context Omission*).

## Slide 8 — System Architecture & Stack
- **Frontend**: React, JavaScript, Tailwind CSS, React Hooks, Context API, Recharts, Axios.
- **Design**: Figma & Canva dark navy/teal glassmorphic design system.
- **Analytics**: Python, Pandas, NumPy, SQL.
- **Integration**: Flask REST API (Axios adapter) tested via Postman, collaborated on GitHub.

## Slide 9 — Live Interactive Demo Walkthrough (60 seconds)
1. Sign in via One-Click Demo Access.
2. Load Tanglish message in **Customer Portal** → generate & confirm Intent Receipt.
3. Switch to **Company Portal** → click *Simulate Wrong Refund* → watch **BLOCK** fire live.
4. Click *Apply Safe Replacement* or resolve via Human Escalation → watch **APPROVE** update **Admin Dashboard** KPIs & charts immediately.

## Slide 10 — Impact & Roadmap
- Prevents erroneous payouts on day one.
- Builds audit-ready trust between multilingual customers and enterprise support teams.
- Next steps: Connect live Flask REST API + production NLP extraction + multi-channel WhatsApp/email webhooks.
