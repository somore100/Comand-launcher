"""about_dialog -- the About box: version, what the app is, and where to find it."""
import platform
import sys
import tkinter as tk

from .config import APP_NAME, APP_VERSION, GITHUB_REPO
from .theme import COLOR_ACCENT, COLOR_BG, COLOR_PANEL, COLOR_SIDEBAR, COLOR_SUBTEXT, COLOR_TEXT, FONT_NORMAL, FONT_SMALL, FONT_TITLE

PROJECT_URL = f"https://github.com/{GITHUB_REPO}"

DESCRIPTION = ("Save the commands, scripts and programs you use again and again, give each a name, and run them "
               "with one click: in a terminal or in the background, on a schedule, at login, or from their own "
               "app-menu shortcut. Your data is a single file on your own computer.")


def build_info():
    kind = "packaged build" if getattr(sys, "frozen", False) else "running from source"
    return f"Version {APP_VERSION}  \u00b7  {kind}  \u00b7  {platform.system()}  \u00b7  Python {platform.python_version()}"


class AboutDialog(tk.Toplevel):
    def __init__(self, master, open_url):
        super().__init__(master, bg=COLOR_BG)
        self.title(f"About {APP_NAME}")
        self.resizable(False, False)
        self.transient(master)

        tk.Label(self, text=APP_NAME, bg=COLOR_BG, fg=COLOR_TEXT, font=FONT_TITLE).pack(anchor="w", padx=20,
                                                                                        pady=(18, 0))
        tk.Label(self, text=build_info(), bg=COLOR_BG, fg=COLOR_SUBTEXT, font=FONT_SMALL).pack(anchor="w", padx=20)
        tk.Label(self, text=DESCRIPTION, bg=COLOR_BG, fg=COLOR_TEXT, font=FONT_NORMAL, wraplength=380,
                 justify="left").pack(anchor="w", padx=20, pady=(12, 8))
        tk.Label(self, text="Free and open source, MIT license.", bg=COLOR_BG, fg=COLOR_SUBTEXT,
                 font=FONT_SMALL).pack(anchor="w", padx=20)
        link = tk.Entry(self, width=52, bg=COLOR_PANEL, fg=COLOR_TEXT, relief="flat", font=FONT_SMALL,
                        readonlybackground=COLOR_PANEL)
        link.insert(0, PROJECT_URL)
        link.configure(state="readonly")  # selectable, so the address can be copied
        link.pack(fill="x", padx=20, pady=(8, 0))

        buttons = tk.Frame(self, bg=COLOR_BG)
        buttons.pack(fill="x", padx=20, pady=16)
        tk.Button(buttons, text="Close", command=self.destroy, bg=COLOR_PANEL, fg=COLOR_TEXT, relief="flat",
                  padx=14, pady=4).pack(side="right")
        tk.Button(buttons, text="Open project page", command=lambda: open_url(PROJECT_URL), bg=COLOR_ACCENT,
                  fg=COLOR_SIDEBAR, relief="flat", padx=14, pady=4).pack(side="right", padx=(0, 8))
