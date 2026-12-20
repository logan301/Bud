"""Save your RustBot Premium key (from your Gumroad receipt email) into premium.key.

The bot notices the new key within a minute, even while it's running. In Discord you can use /premium instead.
"""
import sys

import premium as P

print("=== RustBot Premium key ===")
if not P.GUMROAD_PRODUCT_ID:
    print("RustBot Premium isn't on sale yet.")
    sys.exit(1)
print(f"No key yet? {P.buy_text()}. The key is in your Gumroad receipt email.")
key = input("Paste your key here and press Enter (leave empty to cancel): ").strip()
if not key:
    print("Nothing changed.")
    sys.exit(0)
print("Checking the key with Gumroad...")
res = P.verify(key)
if res.ok:
    P.write_key(key)
    print("The key works and is saved. The bot switches to Premium within a minute (or as soon as it starts).")
elif not res.definite:
    P.write_key(key)
    print(f"{res.reason} The key is saved anyway; the bot checks it again once Gumroad can be reached.")
else:
    print(f"Not saved: {res.reason}")
    sys.exit(1)
