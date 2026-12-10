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

## 2. Provisioned Azure Resources & Approved Budget (Option A)

| Parameter | Provisioned / Approved Value |
| --- | --- |
| **Resource Group** | `rg-career-assistant` (`indiasouthcentral`) |
| **VM SKU** | `Standard_B2ats_v2` (`vm-career-assistant`, `2 vCPU, 1 GiB RAM`, 12-mo 750h/mo free-tier eligible -> `$0.00/mo`) |
| **Swap & Memory Guard** | `2 GiB` SSD swapfile (`/swapfile`, `vm.swappiness=20`), GHCR prebuilt images (`mem_limit: 850m` backend, `96m` frontend, `96m` Caddy) |
| **OS Disk** | `32 GB` `StandardSSD_LRS` (`E4 LRS`, **`$3.00/mo`** in `indiasouthcentral`) |
| **Database** | `Azure Database for PostgreSQL Flexible Server` (`pg-career-e3f68f57`, `Standard_B1ms`, `32 GB` storage, 7-day backup -> 12-mo free-tier eligible `$0.00/mo`) |
| **Public IP & HTTPS** | `pip-career-assistant` (`Standard` Static IPv4 `172.198.74.136`, **`$3.65/mo`**) + Caddy Let's Encrypt TLS (`https://172-198-74-136.sslip.io`) |
| **Estimated Monthly Total** | **`~$6.65 / month`** (`~$79.80 / year`, below the `$8.33/mo` maximum cap; `~$20.20` annual buffer) |
| **Hard Maximum Approved Monthly Estimate** | **`$8.33 / month`** |

All deployment and maintenance scripts MUST execute [`deploy/azure_safety_guard.ps1`](deploy/azure_safety_guard.ps1) (or verify equivalent `az account` + `subscriptionPolicies.spendingLimit == "On"` checks) before creating or modifying any resource. If `spendingLimit != "On"` or the subscription offer changes away from `AzureForStudents_*`, abort immediately.

---

## 3. Budget Monitoring, Thresholds & Safe Shutdown

Azure Consumption Budgets configured on `f05c8476-6805-429f-9c42-71b256f0b771` notify `ramcharankadiyala05@gmail.com`:
- `student-credit-annual-guard`: thresholds at **25%**, **50%**, **75%**, and **90%** of budget amount
- `student-monthly-8usd-guard`: monthly actual (`75%`, `100%`) and forecasted (`100%`) alerts

*(Currency note: Azure's Consumption API reports `currentSpend.unit = "INR"` on this Indian billing profile. Keep the native Azure `spendingLimit = On` as the primary hard dollar safeguard, and optionally adjust budget `amount` in Azure Portal Cost Management if you wish thresholds evaluated in INR ~₹8,500 vs USD 100.)*

### Critical Azure Budget Behavior Note
**Azure Budgets are alerting-only mechanisms—they do NOT automatically enforce spending caps or stop VMs on their own.** Likewise, configuring fully automated VM shutdown inside Azure requires an Action Group calling a Logic App / Automation Runbook or storing privileged Azure credentials in GitHub Secrets; therefore [`deploy/azure_emergency_shutdown.ps1`](deploy/azure_emergency_shutdown.ps1) is provided for safe one-command manual deallocation upon receiving the 90% warning, while the **native Azure for Students Spending Limit (`On`)** guarantees `$0` personal liability even without intervention.

### Safe Emergency Shutdown Procedure (At 90% or Suspicious Usage)
1. Download the latest `/home/azureuser/backups/` database & volume archives (`scp` locally, never commit to GitHub).
2. Run the emergency compute shutdown script:
   ```powershell
   .\deploy\azure_emergency_shutdown.ps1 -IncludePostgresStop
   ```
   *(Note: Deallocating the VM stops VM compute billing, whereas the `Standard` Static IPv4 (`~$3.65/mo`) and `32 GB StandardSSD_LRS` OS disk (`~$3.00/mo`) continue accruing storage/IP charges until deleted.)*
3. To reduce ongoing cost to **`$0.00/mo`** immediately while keeping verified backups safely offline:
   ```powershell
   # Run ONLY after verifying local off-VM database + storage backups!
   az group delete --name rg-career-assistant --yes --no-wait
   ```
4. **Never automatically restart resources** stopped for financial protection without explicit owner review.

---

## 4. Credit Expiration Protection (December 10, 2027)

### Advance Review & Backup Schedule
Automated GitHub Actions reminder workflow [`.github/workflows/expiration-guard.yml`](.github/workflows/expiration-guard.yml) checks UTC date daily and opens a GitHub Issue (emailing repo owner) at:
- **September 10, 2027 (T-90 days):** Verify remaining `$100` balance, test backup/restore script, review migration targets.
- **November 10, 2027 (T-30 days):** Export fresh backups and validate restore into local Docker Compose.
- **December 3, 2027 (T-7 days):** Confirm final off-Azure backup archive (`pg_dump` + `app_storage` + `shared_vector_store` + `.env.docker` secrets stored encrypted locally).
- **December 9, 2027 (T-1 day):** Intentionally deallocate/delete Azure VM cleanly if not migrating, or confirm renewal of student eligibility without adding payment cards.

Daily on-VM backups run at `03:00 UTC` via [`deploy/azure_backup.sh`](deploy/azure_backup.sh) (`/home/azureuser/backups/`, 7-day rotation).

### Pre-Expiration Backup & Migration Checklist
1. SSH into VM and stop backend briefly for consistent snapshot (`docker compose stop backend`).
2. Run `pg_dump -Fc --no-owner --no-acl` against PostgreSQL and `tar -czf` on Docker volumes (`app_storage`, `shared_vector_store`).
3. Download backups via `scp` to an encrypted local drive (never push to GitHub) and verify `pg_restore` cleanly inside local Docker Compose.
4. Preserve `.env.docker` securely offline.
5. Migrate cleanly to another host (`docker compose up -d` on Oracle Always Free, local Docker, or another student/free environment) by restoring volumes and DB per [`docs/phase8/BACKUP_AND_RECOVERY_GUIDE.md`](docs/phase8/BACKUP_AND_RECOVERY_GUIDE.md).
6. If no action is taken by December 10, 2027, **do NOT convert to Pay-As-You-Go**—let the Azure subscription disable cleanly with `$0` personal liability.

