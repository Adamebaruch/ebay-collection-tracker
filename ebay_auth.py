#!/usr/bin/env python3
"""
eBay OAuth Authorization Flow
Run this once to get your refresh token, then use ebay_sync.py for daily syncs.
"""
import os, json, urllib.request, urllib.parse, base64, webbrowser
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs

EBAY_APP_ID  = os.environ.get("EBAY_APP_ID", "")
EBAY_CERT_ID = os.environ.get("EBAY_CERT_ID", "")
EBAY_RUNAME  = os.environ.get("EBAY_RUNAME", "")
SECRETS_DIR  = os.path.expanduser("~/.ebay-tracker")
os.makedirs(SECRETS_DIR, exist_ok=True)

AUTH_CODE = None

class OAuthHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        global AUTH_CODE
        params = parse_qs(urlparse(self.path).query)
        if "code" in params:
            AUTH_CODE = params["code"][0]
            self.send_response(200)
            self.send_header("Content-type", "text/html")
            self.end_headers()
            self.wfile.write(b"<h1>Authorization successful! You can close this tab.</h1>")
        else:
            self.send_response(400)
            self.end_headers()

    def log_message(self, format, *args):
        pass  # suppress server logs

def get_auth_url():
    scope = " ".join([
        "https://api.ebay.com/oauth/api_scope",
        "https://api.ebay.com/oauth/api_scope/sell.inventory.readonly",
        "https://api.ebay.com/oauth/api_scope/sell.finances"
    ])
    return (f"https://auth.ebay.com/oauth2/authorize?"
            f"client_id={EBAY_APP_ID}&redirect_uri={EBAY_RUNAME}"
            f"&response_type=code&scope={urllib.parse.quote(scope)}&prompt=login")

def exchange_code(code):
    creds = base64.b64encode(f"{EBAY_APP_ID}:{EBAY_CERT_ID}".encode()).decode()
    data = urllib.parse.urlencode({
        "grant_type": "authorization_code",
        "code": code,
        "redirect_uri": EBAY_RUNAME
    }).encode()
    req = urllib.request.Request("https://api.ebay.com/identity/v1/oauth2/token", data=data,
        headers={"Authorization": f"Basic {creds}", "Content-Type": "application/x-www-form-urlencoded"})
    with urllib.request.urlopen(req) as r:
        return json.load(r)

def main():
    if not all([EBAY_APP_ID, EBAY_CERT_ID, EBAY_RUNAME]):
        print("❌ Missing credentials. Set EBAY_APP_ID, EBAY_CERT_ID, EBAY_RUNAME in your .env file")
        return

    print("eBay Authorization Setup")
    print("=" * 40)
    print("\n1. Opening eBay authorization page in your browser...")
    print("   If it doesn't open, copy this URL:\n")
    url = get_auth_url()
    print(f"   {url}\n")
    webbrowser.open(url)

    print("2. Log in with your eBay seller account and click 'Agree'")
    print("3. You'll be redirected back automatically\n")

    print("Paste the full redirect URL here:")
    redirect_url = input("> ").strip()

    params = parse_qs(urlparse(redirect_url).query)
    code = params.get("code", [None])[0]

    if not code:
        # Try URL-decoded version
        decoded = urllib.parse.unquote(redirect_url)
        params = parse_qs(urlparse(decoded).query)
        code = params.get("code", [None])[0]

    if not code:
        print("❌ Could not extract code from URL. Make sure you pasted the full redirect URL.")
        return

    print("\nExchanging code for tokens...")
    result = exchange_code(code)
    
    if "access_token" not in result:
        print(f"❌ Error: {result}")
        return

    # Save tokens
    open(f"{SECRETS_DIR}/ebay_access.txt", "w").write(result["access_token"])
    if result.get("refresh_token"):
        open(f"{SECRETS_DIR}/ebay_refresh.txt", "w").write(result["refresh_token"])
        print(f"✅ Refresh token saved (valid 18 months)")
    
    print(f"✅ Access token saved")
    print(f"\nYou're all set! Now run: python3 ebay_sync.py")

if __name__ == "__main__":
    main()
