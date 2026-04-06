# 📦 eBay Collection Tracker

Automatically sync your eBay listings to Google Sheets — organized by collection, with avg cost per SKU, profit tracking, % gain/loss, and sold item history across all platforms.

## What It Does

- **Pulls all your active eBay listings** via API
- **Organizes by collection** (CB, U, B, FSU, etc.) — each gets its own tab
- **Shows avg cost per SKU**, avg list price, estimated profit, and % gain/loss
- **Tracks sold items** with net earnings after fees
- **Syncs daily** via cron job — runs at midnight automatically
- **Prints SKU labels** to a Rollo 2x1 label printer

---

## Prerequisites

- Python 3.10+
- A free [eBay Developer account](https://developer.ebay.com)
- A [Google Cloud account](https://console.cloud.google.com) (free)
- A Google account with Google Sheets
- *(Optional)* Rollo label printer for SKU labels

---

## Step 1 — eBay Developer Setup

### 1.1 Create an eBay Developer Account

1. Go to **[developer.ebay.com](https://developer.ebay.com)**
2. Click **"Join"** and sign in with your eBay account

### 1.2 Create an Application

1. Go to **My Account → Application Keys**
2. Click **"Create a Keyset"**
3. Choose **Production** (not Sandbox)
4. Name it anything (e.g. "Collection Tracker")
5. Click **Create**

You'll get three values — save them:
- **App ID** (Client ID) — looks like `YourName-AppName-PRD-xxxxxxxx`
- **Cert ID** — long alphanumeric string
- **Dev ID** — you won't need this

![eBay API Keys page showing App ID and Cert ID fields](docs/images/ebay-keys.png)

### 1.3 Get Your RuName

1. On the same page, scroll to **"User Tokens"**
2. Click **"Get a Token from eBay via Your Application"**
3. Note the **eBay Redirect URL name** (RuName) — looks like `YourName-AppName-PRD-xxxxxx`

![eBay RuName location on the developer portal](docs/images/ebay-runame.png)

---

## Step 2 — Google Sheets Setup

### 2.1 Create a Google Cloud Project

1. Go to **[console.cloud.google.com](https://console.cloud.google.com)**
2. Click **"Select a project" → "New Project"**
3. Name it "eBay Tracker" → **Create**

### 2.2 Enable APIs

In the search bar, enable both:
- **Google Sheets API**
- **Google Drive API**

![Google Cloud API Library with Sheets API enabled](docs/images/google-apis.png)

### 2.3 Create OAuth Credentials

1. Go to **APIs & Services → Credentials**
2. Click **"+ Create Credentials" → "OAuth Client ID"**
3. If prompted, configure consent screen: choose **External** → fill app name → Save
4. Application type: **Desktop app**
5. Click **Create** → **Download JSON**

![Google OAuth credentials creation screen](docs/images/google-oauth.png)

### 2.4 Get Your Refresh Token

You'll need to complete a one-time OAuth flow. The easiest way:

1. Go to **[Google OAuth Playground](https://developers.google.com/oauthplayground)**
2. Click the gear icon → check "Use your own OAuth credentials"
3. Enter your Client ID and Client Secret
4. In the left panel, find and authorize:
   - `https://www.googleapis.com/auth/spreadsheets`
   - `https://www.googleapis.com/auth/drive`
5. Click **"Exchange authorization code for tokens"**
6. Copy the **Refresh Token**

---

## Step 3 — Installation

```bash
# Clone the repo
git clone https://github.com/yourusername/ebay-collection-tracker.git
cd ebay-collection-tracker

# Install dependencies
pip3 install -r requirements.txt

# Copy the example env file
cp .env.example .env
```

---

## Step 4 — Configuration

Edit your `.env` file with your credentials:

```bash
# eBay credentials (from Step 1)
EBAY_APP_ID=YourName-AppName-PRD-xxxxxxxx
EBAY_CERT_ID=PRD-xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
EBAY_RUNAME=YourName-AppName-PRD-xxxxxxxx

# Google credentials (from Step 2)
GOOGLE_CLIENT_ID=xxxxxxxxxxxx-xxxx.apps.googleusercontent.com
GOOGLE_CLIENT_SECRET=GOCSPX-xxxxxxxxxxxxxxxxxx
GOOGLE_REFRESH_TOKEN=1//xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
GOOGLE_SHEET_ID=  # Leave blank for now — filled in Step 5
```

**Load your .env file:**
```bash
export $(cat .env | xargs)
```

---

## Step 5 — Create Your Google Spreadsheet

```bash
python3 setup_google_sheets.py
```

This creates a new spreadsheet and prints the Sheet ID. Copy it into your `.env`:

```
GOOGLE_SHEET_ID=1ZxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxG
```

---

## Step 6 — Authorize eBay

```bash
python3 ebay_auth.py
```

This opens your browser to eBay's auth page. Log in with your **seller account**, click **Agree**, then paste the redirect URL back into the terminal.

![eBay authorization page asking for permission](docs/images/ebay-auth.png)

---

## Step 7 — Run Your First Sync

```bash
export $(cat .env | xargs)
python3 ebay_sync.py
```

You'll see output like:
```
eBay Collection Tracker Sync — 2026-04-06 16:00
1. Authenticating...
   ✅ Both tokens ready
2. Fetching eBay listings...
   Page 1: 100 listings
   Page 2: 100 listings
   Page 3: 58 listings
   ✅ 258 active listings
3. Fetching eBay orders (90 days)...
   ✅ 31 orders
4. Syncing to Google Sheets...
   ✅ CB: 67 active | 6 sold | net $124.63
   ✅ U: 61 active | 13 sold | net $515.89
   ...
✅ Sync complete!
```

Open your Google Sheet and you'll see a tab for each collection!

![Google Sheet with multiple collection tabs and scorecard](docs/images/sheet-overview.png)

---

## Step 8 — Set Up Daily Auto-Sync (Optional)

Add a cron job to sync every night at midnight:

```bash
crontab -e
```

Add this line:
```
0 0 * * * cd /path/to/ebay-collection-tracker && export $(cat .env | xargs) && python3 ebay_sync.py >> sync.log 2>&1
```

---

## Step 9 — Print SKU Labels (Optional, Rollo Printer)

If you have a Rollo label printer with 2x1 inch labels:

```bash
# Print a single label
python3 print_labels.py CB75

# Print a range
python3 print_labels.py CB1 CB83

# Print multiple specific SKUs
python3 print_labels.py CB5 U3 B12
```

---

## How Collections Work

The tracker automatically groups your listings by SKU prefix:

| SKU Format | Collection Tab |
|-----------|----------------|
| CB1, CB2, CB83... | **CB** tab |
| U3!44, U2-3... | **U** tab |
| B5, B12, B31... | **B** tab |
| FSU1, FSU2... | **FSU** tab |

Each collection tab shows:

**📊 Scorecard (top)**
- Total active SKUs | Total sold | Listed value | Total cost | Avg cost/SKU | Net earned | P&L

**💰 Cost Block**
- Enter what you paid for the collection (purchase + transport + other)
- Avg cost per SKU calculates automatically

**📋 Active Listings**
- All current eBay listings with list price, eBay link, estimated profit, and % gain/loss

**💸 Sold Items**
- All sold items with platform, sale price, fees, net profit, and eBay link

---

## Adding Collection Costs

Once the sheet is populated, click on any collection tab and fill in the cost block:

| Row | Field | Example |
|-----|-------|---------|
| B4 | Collection purchase price | `$954.00` |
| B5 | Transport (U-Haul, etc.) | `$53.75` |
| B6 | Other costs (tools, etc.) | `$21.19` |

Once filled in, **every % gain/loss column updates automatically**.

---

## Importing Sold Data from Other Platforms

If you sell on Poshmark, Mercari, Depop, or Etsy — use [Nifty.ai](https://nifty.ai):

1. Go to **app.nifty.ai/analytics/orders**
2. Export as CSV
3. Run the import script:

```bash
python3 import_nifty.py path/to/nifty-export.csv
python3 ebay_sync.py  # resync to update sheet
```

---

## Troubleshooting

**"No eBay refresh token"**
→ Run `python3 ebay_auth.py` to re-authorize

**"HTTP Error 401"**  
→ Your token expired. Re-run `ebay_auth.py`

**"Sheet not found"**  
→ Check `GOOGLE_SHEET_ID` in your `.env` matches the URL of your spreadsheet

**Rollo printer not found**  
→ Make sure Rollo is connected and run `lpstat -p` to see available printers. Update `PRINTER` in `print_labels.py`

---

## File Reference

| File | Purpose |
|------|---------|
| `ebay_sync.py` | Main sync script — run this daily |
| `ebay_auth.py` | One-time eBay OAuth setup |
| `setup_google_sheets.py` | One-time Google Sheets setup |
| `print_labels.py` | Print SKU labels to Rollo printer |
| `.env.example` | Template for credentials |

---

## License

MIT — free to use, modify, and distribute.
