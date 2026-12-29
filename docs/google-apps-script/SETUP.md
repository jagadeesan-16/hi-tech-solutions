# Free Email Notifications Setup (Google Apps Script — ₹0/month)

Uses your shop Gmail (`prm.hitechmobileservice@gmail.com`) via Google Apps Script to send automatic order, repair, PC build, exchange, and CCTV notification emails at **₹0/month** (free Gmail quota: ~100 emails/day; Google Workspace: ~1,500/day).

## Step 1 — Create the Google Apps Script Web App (3 minutes)
1. Sign in to Gmail (`prm.hitechmobileservice@gmail.com`) and open [https://script.google.com](https://script.google.com).
2. Click **New project** and rename it **`HI-Tech-IT-Solutions Email Notifier`**.
3. Delete the placeholder code and paste the entire contents of [`Code.gs`](./Code.gs).
4. Click **Save** (`Ctrl+S`).

## Step 2 — Add the Secret Key (Never hardcode in `Code.gs`)
1. On the left menu, click **Project Settings** (gear icon).
2. Scroll to **Script Properties → Add script property**:
   - **Property:** `WEBHOOK_SECRET`
   - **Value:** A strong random string (32+ characters, e.g. from a password manager). Save this exact value for Render.
3. Click **Save script properties**.

## Step 3 — Deploy as a Web App
1. Click **Deploy → New deployment**.
2. Click the gear icon next to **Select type** → choose **Web app**.
3. Configure:
   - **Description:** `Email Webhook v1`
   - **Execute as:** **Me** (`prm.hitechmobileservice@gmail.com`)
   - **Who has access:** **Anyone** *(safe because `WEBHOOK_SECRET` blocks unauthorized requests)*
4. Click **Deploy**, authorize Gmail sending permission when prompted (*Advanced → Go to project (unsafe) → Allow* is normal for your own personal script).
5. Copy the **Web app URL** — it looks like:
   `https://script.google.com/macros/s/AKfycb.../exec`

## Step 4 — Enable on Render
Open **Render → `hitech-solutions-api` → Environment** and add:

| Key | Value |
|---|---|
| `EMAIL_NOTIFICATIONS_ENABLED` | `true` |
| `GOOGLE_SCRIPT_WEBHOOK_URL` | `https://script.google.com/macros/s/YOUR_ID/exec` |
| `GOOGLE_SCRIPT_WEBHOOK_SECRET` | *(exact same `WEBHOOK_SECRET` from Step 2)* |
| `NOTIFICATION_OWNER_EMAIL` | `prm.hitechmobileservice@gmail.com` *(optional — falls back to Admin Settings shop email)* |

Click **Save Changes** and **Manual Deploy → Deploy latest commit**.

## Events Sent Automatically
- **New Product Order** → Owner alert + customer confirmation (if email entered)
- **New Repair / PC Build / Exchange Request** → Owner alert + customer confirmation
- **New CCTV Inquiry** → Owner alert + customer confirmation
- **Repair Status Update** *(public updates only)* → Customer email
- **CCTV Quotation Sent** → Customer email
- **CCTV Quotation Accepted** → Owner alert
- **Order Status / GPay Verification Update** → Customer email

## Quick Verification
After deploying Render, an `ADMIN` can click **Send Test Email** from `/admin/settings` (or call `POST /api/v1/admin/settings/test-email`), or submit a test repair request with your own email address.

## Security Notes
- FastAPI only allows URLs matching `https://script.google.com/macros/s/.../exec` (prevents SSRF) and only follows Google's single `https://script.googleusercontent.com/` response redirect.
- All dynamic customer fields are HTML-escaped before building email HTML.
- Emails run in FastAPI background tasks after DB commit — a slow or temporarily unavailable Gmail quota **never** fails a customer's order or booking.
