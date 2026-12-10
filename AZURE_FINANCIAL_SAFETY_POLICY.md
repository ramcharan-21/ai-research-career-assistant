# Azure Financial Safety Policy

This policy governs all cloud infrastructure, automated deployment scripts, CI/CD workflows, and ongoing maintenance for the **AI Research & Career Assistant** hosted on **Microsoft Azure for Students**.

**Financial safety takes absolute priority over application availability.**

---

## 1. Subscription & Billing Guardrails (Non-Negotiable)

- **Authorized Subscription:** `Azure for Students` (`f05c8476-6805-429f-9c42-71b256f0b771`)
- **Initial Student Credit:** `$100.00 USD` (`365` days validity)
- **Credit Expiration Date:** **December 10, 2027**
- **Native Azure Spending Limit:** Must remain **`On`** (`AzureForStudents_2018-01-01`)

### Hard Prohibitions
1. **NEVER** upgrade the subscription to Pay-As-You-Go (PAYG).
2. **NEVER** disable, remove, or raise the native Azure spending limit.
3. **NEVER** add a bank account, debit card, or credit card to the subscription.
4. **NEVER** create a paid subscription, enable paid renewals, or purchase a custom domain, support plan, or paid third-party service.
5. **NEVER** upgrade or resize VM/disk/database SKUs automatically.
6. **NEVER** enable paid Google Gemini API billing (`GOOGLE_API_KEY` remains free-tier capped with strict per-user & global quotas).
7. **NEVER** push production `.env` secrets, database dumps, private ChromaDB stores, or user documents to GitHub.

If student credits become exhausted or expire on **December 10, 2027**, **allow all Azure resources to stop/deallocate automatically** rather than adding a payment method or converting to paid billing.

---

## 2. Approved Resource Budget (Option A)

| Parameter | Approved Limit |
| --- | --- |
| **Region** | `indiasouthcentral` (Hyderabad) |
| **VM SKU** | `Standard_B2ats_v2` (`2 vCPU, 1 GiB RAM`, 12-month 750h/mo free-tier eligible) |
| **OS Disk** | `64 GB P6` Premium SSD (within 12-month free Managed Disks allowance) |
| **Public IP** | 1x `Standard` Static IPv4 (`$3.65/mo`) |
| **Target Monthly Cost** | `~$3.65 / month` (`~$43.80 / year`) |
| **Hard Maximum Approved Monthly Estimate** | **`$8.33 / month`** |

All deployment and maintenance scripts MUST execute [`deploy/azure_safety_guard.ps1`](deploy/azure_safety_guard.ps1) (or verify equivalent `az account` + `subscriptionPolicies.spendingLimit == "On"` checks) before creating or modifying any resource. If `spendingLimit != "On"` or the subscription offer changes away from `AzureForStudents_*`, abort immediately.

---

## 3. Budget Monitoring, Thresholds & Safe Shutdown

Azure Consumption Budget alerts notify `ramcharankadiyala05@gmail.com` at:
- **`$25` (25%)** — Early notification
- **`$50` (50%)** — Spending review
- **`$75` (75%)** — High usage warning
- **`$90` (90%)** — Critical warning & mandatory manual/scripted compute shutdown

### Critical Azure Budget Behavior Note
**Azure Budgets are alerting-only mechanisms—they do NOT automatically enforce spending caps or stop VMs on their own.** The **native Azure for Students Spending Limit (`On`)** is the authoritative billing safeguard that suspends the subscription at `$0` remaining credits without charging personal funds.

### Safe Emergency Shutdown Procedure (At `$90` or Suspicious Usage)
1. Back up PostgreSQL, uploaded documents, and ChromaDB volumes off-VM cleanly (never commit backups to GitHub).
2. Deallocate the VM compute immediately (note: `az vm deallocate` stops VM compute billing, **whereas a Standard Static Public IP (`$3.65/mo`) and any non-free Managed Disk snapshot/storage continue accruing small daily charges until deleted**):
   ```powershell
   az vm deallocate --resource-group rg-career-assistant --name vm-career-assistant
   ```
3. To reduce ongoing cost to **`$0.00/mo`** immediately while keeping backups safe locally, delete the resource group only **after** downloading verified backups:
   ```powershell
   # Run ONLY after verifying local off-VM database + storage backups!
   az group delete --name rg-career-assistant --yes --no-wait
   ```
4. **Never automatically restart resources** stopped for financial protection without explicit owner review.

---

## 4. Credit Expiration Protection (December 10, 2027)

### Advance Review & Backup Schedule
- **September 10, 2027 (T-90 days):** Verify remaining `$100` balance, test backup/restore script, review migration targets.
- **November 10, 2027 (T-30 days):** Export fresh backups and validate restore into local Docker Compose.
- **December 3, 2027 (T-7 days):** Confirm final off-Azure backup archive (`pg_dump` + `app_storage` + `shared_vector_store` + `.env.docker` secrets stored encrypted locally).
- **December 9, 2027 (T-1 day):** Intentionally deallocate/delete Azure VM cleanly if not migrating, or confirm renewal of student eligibility without adding payment cards.

### Pre-Expiration Backup & Migration Checklist
1. SSH into VM and stop backend briefly for consistent snapshot (`docker compose stop backend`).
2. Run `pg_dump -Fc --no-owner --no-acl` against PostgreSQL and `tar -czf` on Docker volumes (`app_storage`, `shared_vector_store`).
3. Download backups via `scp` to an encrypted local drive (never push to GitHub) and verify `pg_restore` cleanly inside local Docker Compose.
4. Preserve `.env.docker` securely offline.
5. Migrate cleanly to another host (`docker compose up -d` on Oracle Always Free, local Docker, or another student/free environment) by restoring volumes and DB per [`docs/phase8/BACKUP_AND_RECOVERY_GUIDE.md`](docs/phase8/BACKUP_AND_RECOVERY_GUIDE.md).
6. If no action is taken by December 10, 2027, **do NOT convert to Pay-As-You-Go**—let the Azure subscription disable cleanly with `$0` personal liability.

