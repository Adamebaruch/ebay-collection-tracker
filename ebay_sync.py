#!/usr/bin/env python3
"""
eBay Collection Tracker — Main Sync Script
Pulls all active eBay listings and syncs them to Google Sheets.
Each collection (e.g. CB, U, B) gets its own tab with:
  - Active listings with avg cost, profit, and % gain/loss
  - Sold items with net earnings and platform
  - Collection scorecard with P&L
"""
import json, os, re, urllib.request, urllib.parse, base64
from collections import defaultdict
from datetime import datetime, timedelta

# ── Load credentials from environment ─────────────────────────────────────────
EBAY_APP_ID   = os.environ.get("EBAY_APP_ID", "")
EBAY_CERT_ID  = os.environ.get("EBAY_CERT_ID", "")
EBAY_RUNAME   = os.environ.get("EBAY_RUNAME", "")
GOOGLE_CLIENT_ID     = os.environ.get("GOOGLE_CLIENT_ID", "")
GOOGLE_CLIENT_SECRET = os.environ.get("GOOGLE_CLIENT_SECRET", "")
GOOGLE_REFRESH_TOKEN = os.environ.get("GOOGLE_REFRESH_TOKEN", "")
SHEET_ID             = os.environ.get("GOOGLE_SHEET_ID", "")
TELEGRAM_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "")
TELEGRAM_CHAT  = os.environ.get("TELEGRAM_CHAT_ID", "")

# ── Token storage ──────────────────────────────────────────────────────────────
SECRETS_DIR = os.path.expanduser("~/.ebay-tracker")
os.makedirs(SECRETS_DIR, exist_ok=True)

def save_token(name, value):
    open(f"{SECRETS_DIR}/{name}.txt", "w").write(value)

def load_token(name):
    path = f"{SECRETS_DIR}/{name}.txt"
    return open(path).read().strip() if os.path.exists(path) else ""

# ── eBay Auth ──────────────────────────────────────────────────────────────────
def get_ebay_token():
    """Get fresh eBay access token using stored refresh token."""
    refresh = load_token("ebay_refresh")
    if not refresh:
        raise ValueError("No eBay refresh token. Run: python3 ebay_auth.py first")

    creds = base64.b64encode(f"{EBAY_APP_ID}:{EBAY_CERT_ID}".encode()).decode()
    data = urllib.parse.urlencode({
        "grant_type": "refresh_token",
        "refresh_token": refresh,
        "scope": "https://api.ebay.com/oauth/api_scope https://api.ebay.com/oauth/api_scope/sell.inventory.readonly"
    }).encode()
    req = urllib.request.Request("https://api.ebay.com/identity/v1/oauth2/token", data=data,
        headers={"Authorization": f"Basic {creds}", "Content-Type": "application/x-www-form-urlencoded"})
    with urllib.request.urlopen(req) as r:
        result = json.load(r)
    token = result["access_token"]
    if result.get("refresh_token"):
        save_token("ebay_refresh", result["refresh_token"])
    save_token("ebay_access", token)
    return token

# ── Google Auth ────────────────────────────────────────────────────────────────
def get_google_token():
    """Get fresh Google access token."""
    data = urllib.parse.urlencode({
        "client_id": GOOGLE_CLIENT_ID,
        "client_secret": GOOGLE_CLIENT_SECRET,
        "refresh_token": GOOGLE_REFRESH_TOKEN,
        "grant_type": "refresh_token"
    }).encode()
    req = urllib.request.Request("https://oauth2.googleapis.com/token", data=data,
        headers={"Content-Type": "application/x-www-form-urlencoded"})
    with urllib.request.urlopen(req) as r:
        return json.load(r)["access_token"]

# ── eBay API ───────────────────────────────────────────────────────────────────
def fetch_listings(token):
    """Pull all active listings from eBay."""
    all_items = []
    page = 1
    while True:
        body = f'''<?xml version="1.0" encoding="utf-8"?>
<GetMyeBaySellingRequest xmlns="urn:ebay:apis:eBLBaseComponents">
  <ActiveList>
    <Include>true</Include>
    <Pagination><EntriesPerPage>100</EntriesPerPage><PageNumber>{page}</PageNumber></Pagination>
  </ActiveList>
</GetMyeBaySellingRequest>'''
        req = urllib.request.Request("https://api.ebay.com/ws/api.dll",
            data=body.encode(), method="POST",
            headers={"X-EBAY-API-CALL-NAME":"GetMyeBaySelling","X-EBAY-API-APP-NAME":EBAY_APP_ID,
                     "X-EBAY-API-SITEID":"0","X-EBAY-API-COMPATIBILITY-LEVEL":"967",
                     "X-EBAY-API-IAF-TOKEN":token,"Content-Type":"text/xml"})
        with urllib.request.urlopen(req) as r:
            raw = r.read().decode()

        item_blocks = re.findall(r'<Item>(.*?)</Item>', raw, re.DOTALL)
        total_pg = re.findall(r'<TotalNumberOfPages>(\d+)</TotalNumberOfPages>', raw)

        for block in item_blocks:
            item_id = re.findall(r'<ItemID>(\d+)</ItemID>', block)
            title   = re.findall(r'<Title>(.*?)</Title>', block)
            sku     = re.findall(r'<SKU>(.*?)</SKU>', block)
            price   = re.findall(r'<CurrentPrice[^>]*>(.*?)</CurrentPrice>', block)
            iid = item_id[0] if item_id else ""
            all_items.append({
                "sku":   sku[0].strip() if sku else "",
                "title": title[0] if title else "",
                "item_id": iid,
                "price": price[0] if price else "",
                "link":  f"https://www.ebay.com/itm/{iid}" if iid else ""
            })

        print(f"  Page {page}: {len(item_blocks)} listings")
        if not total_pg or page >= int(total_pg[0]): break
        page += 1
    return all_items

def fetch_orders(token):
    """Pull completed orders from last 90 days (3x30-day windows)."""
    from datetime import timezone
    all_orders = []
    now = datetime.now(timezone.utc)

    for i in range(3):
        end   = now - timedelta(days=i*30)
        start = end - timedelta(days=30)
        body = f'''<?xml version="1.0" encoding="utf-8"?>
<GetOrdersRequest xmlns="urn:ebay:apis:eBLBaseComponents">
  <CreateTimeFrom>{start.strftime("%Y-%m-%dT%H:%M:%S.000Z")}</CreateTimeFrom>
  <CreateTimeTo>{end.strftime("%Y-%m-%dT%H:%M:%S.000Z")}</CreateTimeTo>
  <OrderStatus>Completed</OrderStatus>
  <Pagination><EntriesPerPage>100</EntriesPerPage><PageNumber>1</PageNumber></Pagination>
</GetOrdersRequest>'''
        req = urllib.request.Request("https://api.ebay.com/ws/api.dll",
            data=body.encode(), method="POST",
            headers={"X-EBAY-API-CALL-NAME":"GetOrders","X-EBAY-API-APP-NAME":EBAY_APP_ID,
                     "X-EBAY-API-SITEID":"0","X-EBAY-API-COMPATIBILITY-LEVEL":"967",
                     "X-EBAY-API-IAF-TOKEN":token,"Content-Type":"text/xml"})
        with urllib.request.urlopen(req) as r:
            raw = r.read().decode()

        for order in re.findall(r'<Order>(.*?)</Order>', raw, re.DOTALL):
            order_id = re.findall(r'<OrderID>(.*?)</OrderID>', order)
            created  = re.findall(r'<CreatedTime>(.*?)</CreatedTime>', order)
            for t in re.findall(r'<Transaction>(.*?)</Transaction>', order, re.DOTALL):
                title   = re.findall(r'<Title>(.*?)</Title>', t)
                sku     = re.findall(r'<SKU>(.*?)</SKU>', t)
                item_id = re.findall(r'<ItemID>(.*?)</ItemID>', t)
                price   = re.findall(r'<TransactionPrice[^>]*>(.*?)</TransactionPrice>', t)
                sale = float(price[0]) if price else 0
                fee  = round(sale * 0.129, 2)
                net  = round(sale - fee, 2)
                all_orders.append({
                    "sku": sku[0] if sku else "",
                    "title": title[0] if title else "",
                    "item_id": item_id[0] if item_id else "",
                    "sale_price": str(sale), "fee": str(fee), "net": str(net),
                    "date": created[0][:10] if created else "",
                    "order_id": order_id[0] if order_id else "",
                    "platform": "eBay"
                })
        print(f"  Orders window {i+1}: {len(all_orders)} total")
    return all_orders

# ── Google Sheets API ──────────────────────────────────────────────────────────
def sheets_api(g_token, method, path, body=None):
    url = f"https://sheets.googleapis.com/v4{path}"
    data = json.dumps(body).encode() if body else None
    req = urllib.request.Request(url, data=data, method=method,
        headers={"Authorization": f"Bearer {g_token}", "Content-Type": "application/json"})
    with urllib.request.urlopen(req) as r: return json.load(r)

def write_tab(g_token, tab, values):
    rng = f"'{tab}'!A1"
    url = f"https://sheets.googleapis.com/v4/spreadsheets/{SHEET_ID}/values/{urllib.parse.quote(rng)}?valueInputOption=USER_ENTERED"
    req = urllib.request.Request(url, data=json.dumps({"range":rng,"majorDimension":"ROWS","values":values}).encode(), method="PUT",
        headers={"Authorization": f"Bearer {g_token}", "Content-Type": "application/json"})
    with urllib.request.urlopen(req) as r: return json.load(r)

def clear_tab(g_token, tab):
    url = f"https://sheets.googleapis.com/v4/spreadsheets/{SHEET_ID}/values/{urllib.parse.quote(tab+'!A1:Z500')}:clear"
    req = urllib.request.Request(url, data=b'{}', method="POST",
        headers={"Authorization": f"Bearer {g_token}", "Content-Type": "application/json"})
    with urllib.request.urlopen(req) as r: return json.load(r)

def collection_prefix(sku):
    m = re.match(r'^([A-Za-z!]+)', sku) if sku else None
    return m.group(1).upper() if m else "NO-SKU"

# ── Build collection tab ───────────────────────────────────────────────────────
def build_collection_tab(g_token, prefix, active, sold, costs=None):
    """Build a formatted sheet tab for one collection."""
    c1 = costs[0] if costs else 0
    c2 = costs[1] if costs else 0
    c3 = costs[2] if costs else 0
    total_listed = sum(float(i.get("price","0") or 0) for i in active)
    total_net    = sum(float(i.get("net","0") or 0) for i in sold)

    DB={"red":0.16,"green":0.31,"blue":0.55}
    MB={"red":0.78,"green":0.87,"blue":0.96}
    GR={"red":0.82,"green":0.94,"blue":0.80}
    WH={"red":1.0,"green":1.0,"blue":1.0}
    LG={"red":0.95,"green":0.95,"blue":0.95}

    rows=[
        [f"{prefix} Collection"],
        [],
        ["Cost Item","Amount","","Summary","Value"],
        ["Collection Purchase",c1,"","Active SKUs",len(active)],
        ["Transport / Other",c2,"","Sold SKUs",len(sold)],
        ["Additional Costs",c3,"","Total Listed Value",total_listed],
        ["Total Cost","=B4+B5+B6","","Avg List Price / SKU","=IFERROR(E6/E4,0)"],
        ["Avg Cost / SKU","=IFERROR(B7/(E4+E5),0)","","Net Earned",""],
        ["","","","P&L",""],
        [],
        ["Scorecard","Active SKUs","Sold SKUs","Listed $","Total Cost","Avg Cost/SKU","Avg List/SKU","Net Earned","P&L $","P&L %"],
    ]
    sc=len(rows)+1
    rows.append(["",len(active),len(sold),total_listed,"=B7","=$B$8",f"=IFERROR(D{sc}/B{sc},0)","","",""])
    rows+=[[],[]]
    ah=len(rows)+1
    rows.append(["SKU","Title","List Price","eBay Link","Avg Cost/SKU","Avg List/SKU","Est. Profit","Est. % Gain/Loss"])
    ads=len(rows)+1
    for item in sorted(active, key=lambda x: x.get('sku','')):
        r=len(rows)+1
        p=float(item.get('price','0') or 0)
        rows.append([item.get('sku',''),item.get('title',''),p,item.get('link',''),
            "=$B$8",f"=IFERROR($D${sc}/$B${sc},0)",f"=C{r}-$B$8",f"=IFERROR((C{r}-$B$8)/$B$8,0)"])
    ade=len(rows); atr=len(rows)+1
    rows.append(["TOTALS","",f"=SUM(C{ads}:C{ade})","","","",f"=SUM(G{ads}:G{ade})",f"=IFERROR(G{atr}/(B8*B{sc}),0)"])
    rows.append([])
    sh=len(rows)+1
    rows.append(["SKU","Title","Platform","Sale Price","Shipping","Fees","Net Profit","Avg Cost/SKU","$ Gain/Loss","% Gain/Loss","Date","Link"])
    sds=len(rows)+1
    for item in sorted(sold, key=lambda x: x.get('date','')):
        r=len(rows)+1
        iid = item.get('item_id','')
        link = f"https://www.ebay.com/itm/{iid}" if iid else ""
        rows.append([item.get('sku',''),item.get('title',''),item.get('platform','eBay'),
            float(item.get('sale_price','0') or 0),0,float(item.get('fee','0') or 0),
            float(item.get('net','0') or 0),"=$B$8",f"=G{r}-$B$8",f"=IFERROR((G{r}-$B$8)/$B$8,0)",
            item.get('date',''),link])
    sde=len(rows); str_=len(rows)+1
    rows.append(["TOTALS","","",f"=SUM(D{sds}:D{sde})","",f"=SUM(F{sds}:F{sde})",
        f"=SUM(G{sds}:G{sde})","",f"=SUM(I{sds}:I{sde})",f"=IFERROR(I{str_}/($B$8*C{sc}),0)","",""])
    rows[sc-1][7]=f"=G{str_}"; rows[sc-1][8]=f"=G{str_}-E{sc}"; rows[sc-1][9]=f"=IFERROR(I{sc}/E{sc},0)"
    rows[7][4]=f"=G{str_}"; rows[8][4]=f"=G{str_}-B7"

    clear_tab(g_token, prefix); write_tab(g_token, prefix, rows)

    # Get sheet ID for formatting
    meta = sheets_api(g_token, "GET", f"/spreadsheets/{SHEET_ID}")
    tab_ids = {s["properties"]["title"]: s["properties"]["sheetId"] for s in meta["sheets"]}
    if prefix not in tab_ids: return
    sid = tab_ids[prefix]

    reqs=[
        {"repeatCell":{"range":{"sheetId":sid,"startRowIndex":0,"endRowIndex":1,"startColumnIndex":0,"endColumnIndex":12},"cell":{"userEnteredFormat":{"backgroundColor":DB,"textFormat":{"bold":True,"foregroundColor":WH,"fontSize":13}}},"fields":"userEnteredFormat.backgroundColor,userEnteredFormat.textFormat"}},
        {"repeatCell":{"range":{"sheetId":sid,"startRowIndex":10,"endRowIndex":11,"startColumnIndex":0,"endColumnIndex":12},"cell":{"userEnteredFormat":{"backgroundColor":MB,"textFormat":{"bold":True}}},"fields":"userEnteredFormat.backgroundColor,userEnteredFormat.textFormat.bold"}},
        {"repeatCell":{"range":{"sheetId":sid,"startRowIndex":sc-1,"endRowIndex":sc,"startColumnIndex":0,"endColumnIndex":12},"cell":{"userEnteredFormat":{"backgroundColor":GR,"textFormat":{"bold":True}}},"fields":"userEnteredFormat.backgroundColor,userEnteredFormat.textFormat.bold"}},
        {"repeatCell":{"range":{"sheetId":sid,"startRowIndex":ah-1,"endRowIndex":ah,"startColumnIndex":0,"endColumnIndex":8},"cell":{"userEnteredFormat":{"backgroundColor":MB,"textFormat":{"bold":True}}},"fields":"userEnteredFormat.backgroundColor,userEnteredFormat.textFormat.bold"}},
        {"repeatCell":{"range":{"sheetId":sid,"startRowIndex":atr-1,"endRowIndex":atr,"startColumnIndex":0,"endColumnIndex":8},"cell":{"userEnteredFormat":{"backgroundColor":GR,"textFormat":{"bold":True}}},"fields":"userEnteredFormat.backgroundColor,userEnteredFormat.textFormat.bold"}},
        {"repeatCell":{"range":{"sheetId":sid,"startRowIndex":sh-1,"endRowIndex":sh,"startColumnIndex":0,"endColumnIndex":12},"cell":{"userEnteredFormat":{"backgroundColor":MB,"textFormat":{"bold":True}}},"fields":"userEnteredFormat.backgroundColor,userEnteredFormat.textFormat.bold"}},
        {"repeatCell":{"range":{"sheetId":sid,"startRowIndex":str_-1,"endRowIndex":str_,"startColumnIndex":0,"endColumnIndex":12},"cell":{"userEnteredFormat":{"backgroundColor":GR,"textFormat":{"bold":True}}},"fields":"userEnteredFormat.backgroundColor,userEnteredFormat.textFormat.bold"}},
        {"repeatCell":{"range":{"sheetId":sid,"startRowIndex":ads-1,"endRowIndex":atr,"startColumnIndex":7,"endColumnIndex":8},"cell":{"userEnteredFormat":{"numberFormat":{"type":"PERCENT","pattern":"0.00%"}}},"fields":"userEnteredFormat.numberFormat"}},
        {"repeatCell":{"range":{"sheetId":sid,"startRowIndex":sds-1,"endRowIndex":str_,"startColumnIndex":9,"endColumnIndex":10},"cell":{"userEnteredFormat":{"numberFormat":{"type":"PERCENT","pattern":"0.00%"}}},"fields":"userEnteredFormat.numberFormat"}},
        *[{"repeatCell":{"range":{"sheetId":sid,"startRowIndex":ads-1,"endRowIndex":atr,"startColumnIndex":c,"endColumnIndex":c+1},"cell":{"userEnteredFormat":{"numberFormat":{"type":"CURRENCY","pattern":"$#,##0.00"}}},"fields":"userEnteredFormat.numberFormat"}} for c in [2,4,5,6]],
        *[{"repeatCell":{"range":{"sheetId":sid,"startRowIndex":sds-1,"endRowIndex":str_,"startColumnIndex":c,"endColumnIndex":c+1},"cell":{"userEnteredFormat":{"numberFormat":{"type":"CURRENCY","pattern":"$#,##0.00"}}},"fields":"userEnteredFormat.numberFormat"}} for c in [3,5,6,7,8]],
        {"updateSheetProperties":{"properties":{"sheetId":sid,"gridProperties":{"frozenRowCount":1}},"fields":"gridProperties.frozenRowCount"}},
    ]
    sheets_api(g_token, "POST", f"/spreadsheets/{SHEET_ID}:batchUpdate", {"requests": reqs})
    print(f"  ✅ {prefix}: {len(active)} active | {len(sold)} sold | net ${total_net:.2f}")

# ── Main ───────────────────────────────────────────────────────────────────────
def main():
    print(f"eBay Collection Tracker Sync — {datetime.now().strftime('%Y-%m-%d %H:%M')}")

    print("\n1. Authenticating...")
    ebay_token   = get_ebay_token()
    google_token = get_google_token()
    print("   ✅ Both tokens ready")

    print("\n2. Fetching eBay listings...")
    listings = fetch_listings(ebay_token)
    print(f"   ✅ {len(listings)} active listings")

    print("\n3. Fetching eBay orders (90 days)...")
    orders = fetch_orders(ebay_token)
    print(f"   ✅ {len(orders)} orders")

    # Group by collection prefix
    collections_active = defaultdict(list)
    collections_sold   = defaultdict(list)
    for item in listings:
        collections_active[collection_prefix(item.get("sku",""))].append(item)
    for item in orders:
        collections_sold[collection_prefix(item.get("sku",""))].append(item)

    print(f"\n4. Syncing to Google Sheets...")
    all_prefixes = set(collections_active.keys()) | set(collections_sold.keys())

    # Ensure tabs exist
    meta = sheets_api(google_token, "GET", f"/spreadsheets/{SHEET_ID}")
    existing = {s["properties"]["title"] for s in meta["sheets"]}
    new_tabs = all_prefixes - existing
    if new_tabs:
        reqs = [{"addSheet": {"properties": {"title": t}}} for t in sorted(new_tabs)]
        sheets_api(google_token, "POST", f"/spreadsheets/{SHEET_ID}:batchUpdate", {"requests": reqs})

    for prefix in sorted(all_prefixes):
        if prefix == "NO-SKU": continue
        build_collection_tab(google_token, prefix,
            collections_active.get(prefix, []),
            collections_sold.get(prefix, []))

    print(f"\n✅ Sync complete!")

if __name__ == "__main__":
    main()
