# ClariX Stage 2 Local Demonstration Guide (Windows)

## 1. Run the SDK End-to-End IT Demo

```powershell
Set-Location D:\ClariX-Team
.\.venv\Scripts\python.exe examples\backend\stage2_it_demo.py
```

Covers receipt creation (v1), client confirmation, blocking production deployment (`CRITICAL`), approving corrected UAT deployment, issuing simulator-only token, executing once, idempotent retry (no duplicate), and amending the receipt to invalidate a stale unused approval.

## 2. Seed Local-Only Synthetic Accounts (Optional, for Swagger / HTTP Testing)

```powershell
Set-Location D:\ClariX-Team
.\.venv\Scripts\python.exe scripts\setup_demo_accounts.py
```

This creates synthetic users with **scrypt hashes** in `instance\clarix_stage2_dev.db` (ignored by Git) and prints generated local passwords once to your terminal. To choose your own temporary local passphrase:

```powershell
$env:CLARIX_DEMO_PASSWORD = "YourLocalDevPassphrase"
.\.venv\Scripts\python.exe scripts\setup_demo_accounts.py
```

## 3. Start the Backend Server

```powershell
Set-Location D:\ClariX-Team
.\scripts\run_dev.ps1
# Or explicitly pick a port:
$env:CLARIX_PORT = "8001"
.\.venv\Scripts\python.exe -m api.app
```

Open Swagger UI at `http://127.0.0.1:<port>/docs`, click **Authorize**, call `POST /api/v1/auth/login` with a synthetic account, and paste the returned `access_token` into **BearerAuth**.

## 4. Troubleshooting

- **Port already in use**: `api.app` automatically finds the next free localhost port and prints the actual URLs.
- **401 AUTH_REQUIRED**: Include `Authorization: Bearer <access_token>`.
- **403 CLIENT_CONFIRMATION_ONLY**: Switch to the owning `client` account to confirm/correct/cancel a receipt.
- **400 INVALID_IDEMPOTENCY_KEY**: Provide header `Idempotency-Key: <unique-key>` on `POST /api/v1/sandbox/actions/execute`.
- **409 APPROVAL_INVALIDATED**: The client amended the receipt after approval issuance; re-confirm the new receipt and re-verify.
- **Reset local dev DB**: Stop the server and delete `instance\clarix_stage2_dev.db`, then re-run `scripts\setup_demo_accounts.py`.
