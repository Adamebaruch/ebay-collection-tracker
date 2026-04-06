#!/usr/bin/env python3
"""
Google Sheets Setup
Creates a new spreadsheet and sets up the initial structure.
Run once after completing Google OAuth setup.
"""
import os, json, urllib.request, urllib.parse

GOOGLE_CLIENT_ID     = os.environ.get("GOOGLE_CLIENT_ID", "")
GOOGLE_CLIENT_SECRET = os.environ.get("GOOGLE_CLIENT_SECRET", "")
GOOGLE_REFRESH_TOKEN = os.environ.get("GOOGLE_REFRESH_TOKEN", "")

def get_token():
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

def create_spreadsheet(token, title="eBay Collection Tracker"):
    payload = json.dumps({
        "properties": {"title": title},
        "sheets": [{"properties": {"title": "Summary", "index": 0}}]
    }).encode()
    req = urllib.request.Request(
        "https://sheets.googleapis.com/v4/spreadsheets",
        data=payload, method="POST",
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"})
    with urllib.request.urlopen(req) as r:
        result = json.load(r)
    return result["spreadsheetId"], result["spreadsheetUrl"]

def main():
    print("Setting up Google Sheets...")
    token = get_token()
    sheet_id, url = create_spreadsheet(token)
    print(f"✅ Spreadsheet created!")
    print(f"   URL: {url}")
    print(f"\nAdd this to your .env file:")
    print(f"   GOOGLE_SHEET_ID={sheet_id}")

if __name__ == "__main__":
    main()
