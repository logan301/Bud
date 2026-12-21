"""Save Discord bot token + channel id into config.json (token input is hidden, Ctrl+V pastes)."""
from __future__ import annotations

import sys
from getpass import getpass

import old_layout  # noqa: F401  moves settings from older installs into app/ first
from config import clean_discord_token, discord_token_ok, load_config, save_config


def _clipboard_text() -> str:
    """Text on the Windows clipboard ('' if there's none)."""
    import ctypes
    from ctypes import wintypes

    user32, kernel32 = ctypes.windll.user32, ctypes.windll.kernel32
    user32.GetClipboardData.restype = wintypes.HANDLE
    kernel32.GlobalLock.argtypes = [wintypes.HGLOBAL]
    kernel32.GlobalLock.restype = wintypes.LPVOID
    kernel32.GlobalUnlock.argtypes = [wintypes.HGLOBAL]
    if not user32.OpenClipboard(None):
        return ""
    try:
        handle = user32.GetClipboardData(13)          # CF_UNICODETEXT
        ptr = kernel32.GlobalLock(handle) if handle else None
        if not ptr:
            return ""
        try:
            return ctypes.wstring_at(ptr)
        finally:
            kernel32.GlobalUnlock(handle)
    finally:
        user32.CloseClipboard()


def read_input(prompt: str, hide: bool = True, getch=None, clipboard=_clipboard_text) -> str:
    """Like getpass (hide=True) or input(), but on Windows Ctrl+V always pastes (getpass would save the Ctrl+V
    key itself, and some consoles do the same for input()). Hidden characters show as * so you can see the
    paste worked."""
    if getch is None:
        try:
            import msvcrt
        except ImportError:                          # Linux/macOS: the terminal pastes by itself
            return getpass(prompt) if hide else input(prompt)
        getch = msvcrt.getwch
    out = sys.stdout
    out.write(prompt)
    out.flush()
    chars: list[str] = []

    def add(text: str) -> None:
        text = "".join(ch for ch in text if ch.isprintable())
        chars.extend(text)
        out.write("*" * len(text) if hide else text)

    while True:
        c = getch()
        if c in ("\r", "\n"):
            break
        if c == "\x03":                              # Ctrl+C
            out.write("\n")
            raise KeyboardInterrupt
        if c == "\x16":                              # Ctrl+V
            add(clipboard())
        elif c == "\x08":                            # Backspace
            if chars:
                chars.pop()
                out.write("\b \b")
        elif c in ("\x00", "\xe0"):                  # arrow and F keys send a second code: skip both
            getch()
        else:
            add(c)                                   # typed, or pasted with a right-click
        out.flush()
    out.write("\n")
    out.flush()
    return "".join(chars)


def ask_token(has_one: bool) -> str:
    """Returns a cleaned-up token, or '' to keep the current one."""
    while True:
        token = clean_discord_token(read_input("Paste Discord bot token (hidden, then Enter): "))
        half = token[:len(token) // 2]
        if len(token) % 2 == 0 and token == half * 2 and discord_token_ok(half):
            token = half                             # pasted twice
        if not token and has_one:
            print("Kept the token you already had.")
            return ""
        if discord_token_ok(token):
            return token
        if not token:
            print("Nothing was pasted. Copy the token first (Developer Portal -> Bot -> Reset Token -> Copy), "
                  "or press Ctrl+C to stop.")
        else:
            print(f"That's not a Discord bot token ({len(token)} characters; a token is about 70, like "
                  "XXXX.XXXX.XXXX). Copy it again (Developer Portal -> Bot -> Reset Token -> Copy).")


def main() -> None:
    cfg = load_config()
    token = ask_token(discord_token_ok(clean_discord_token(cfg["discord"].get("token"))))
    while True:
        ch = read_input("Paste channel ID: ", hide=False).strip()
        if ch.isdigit():
            break
        print("Channel ID should be digits only (right-click channel -> Copy Channel ID).")
    if token:
        cfg["discord"]["token"] = token
    cfg["discord"]["channel_id"] = int(ch)
    save_config(cfg)
    print("Saved. Restart the bot to connect to Discord.")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("Cancelled - nothing was saved.")
