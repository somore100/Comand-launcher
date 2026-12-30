"""entry_dialog -- The Add/Edit Entry dialog and its emoji, installed-app and input-box popups."""
from tkinter import filedialog
from tkinter import messagebox
import os
import re
import shutil
import tkinter as tk
from tkinter import ttk
import uuid
from .compat import HAVE_PYNPUT
from .apps import find_installed_apps
from .autostart import entry_autostart_enabled
from .browser import BROWSER_PROFILE_ENV, browser_profile_path
from .data import _load_config
from .hotkeys import HotkeyRecorderDialog
from . import schedule_spec
from .placeholders import extract_placeholders
from .platform_utils import is_linux, is_mac, is_windows
from . import routine as rt
from .execution import looks_like_program, program_path_hint, program_type_label
from .automation_help_dialog import AutomationHelpDialog
from .routine_dialog import RoutineDialog
from .privilege import ADMIN_ASK, ADMIN_OFF, ADMIN_REMEMBER, admin_choice_labels, plan_admin, supports_admin
from .scrollframe import CollapsibleSection, ScrollableBody, fit_dialog
from .scheduling import SCHEDULE_WEEKDAYS
from .theme import COLOR_ACCENT, COLOR_ACCENT_DIM, COLOR_BG, COLOR_PANEL, COLOR_RED, COLOR_SELECT, COLOR_SIDEBAR, COLOR_SUBTEXT, COLOR_TEXT, DEFAULT_ICON, EMOJI_CHOICES, FONT_HEADING, FONT_MONO, FONT_NORMAL, FONT_SMALL, UNCATEGORIZED


# Emoji picker popup
# ---------------------------------------------------------------------------
class EmojiPicker(tk.Toplevel):
    def __init__(self, master, on_pick):
        super().__init__(master)
        self.title("Choose an icon")
        self.configure(bg=COLOR_BG)
        self.resizable(False, False)
        self.transient(master)
        self.grab_set()

        cols = 8
        frame = tk.Frame(self, bg=COLOR_BG)
        frame.pack(padx=10, pady=10)
        for i, emoji in enumerate(EMOJI_CHOICES):
            r, c = divmod(i, cols)
            btn = tk.Button(frame, text=emoji, font=("Segoe UI", 16), width=2,
                             bg=COLOR_PANEL, fg=COLOR_TEXT, relief="flat",
                             command=lambda e=emoji: self._pick(e, on_pick))
            btn.grid(row=r, column=c, padx=2, pady=2)

        if is_windows():
            hint = "Tip: Win + . also opens Windows' built-in emoji panel here."
        else:
            hint = "Pick a symbol below to use as this entry's icon."
        tk.Label(self, text=hint, bg=COLOR_BG, fg=COLOR_SUBTEXT, font=FONT_SMALL,
                 wraplength=280, justify="left").pack(padx=10, pady=(0, 10), anchor="w")

    def _pick(self, emoji, callback):
        callback(emoji)
        self.destroy()


# ---------------------------------------------------------------------------
# Installed-app picker popup
# ---------------------------------------------------------------------------
class AppPicker(tk.Toplevel):
    def __init__(self, master, on_pick):
        super().__init__(master)
        self.title("Pick Installed App")
        self.configure(bg=COLOR_BG)
        self.geometry("420x420")
        self.transient(master)
        self.grab_set()

        self.on_pick = on_pick
        self.all_apps = find_installed_apps()

        tk.Label(self, text="Pick Installed App", bg=COLOR_BG, fg=COLOR_TEXT, font=FONT_HEADING
                 ).pack(anchor="w", padx=14, pady=(14, 4))

        if not self.all_apps:
            msg = ("No installed apps were found to scan on this system."
                   if (is_linux() or is_windows() or is_mac())
                   else "App scanning isn't supported on this OS yet.")
            tk.Label(self, text=msg, bg=COLOR_BG, fg=COLOR_SUBTEXT, font=FONT_SMALL,
                     wraplength=380, justify="left").pack(padx=14, pady=10, anchor="w")
            tk.Button(self, text="Close", command=self.destroy, bg=COLOR_PANEL, fg=COLOR_TEXT,
                      relief="flat", padx=12, pady=4).pack(pady=10)
            return

        self.search_var = tk.StringVar()
        self.search_var.trace_add("write", lambda *_: self._refresh())
        search_entry = tk.Entry(self, textvariable=self.search_var, font=FONT_NORMAL, bg=COLOR_PANEL,
                                 fg=COLOR_TEXT, insertbackground=COLOR_TEXT, relief="flat")
        search_entry.pack(fill="x", padx=14, pady=(0, 8), ipady=5)
        search_entry.focus_set()

        list_frame = tk.Frame(self, bg=COLOR_BG)
        list_frame.pack(fill="both", expand=True, padx=14)
        self.listbox = tk.Listbox(list_frame, bg=COLOR_PANEL, fg=COLOR_TEXT, relief="flat",
                                   selectbackground=COLOR_SELECT, font=FONT_NORMAL, activestyle="none")
        self.listbox.pack(side="left", fill="both", expand=True)
        scrollbar = ttk.Scrollbar(list_frame, orient="vertical", command=self.listbox.yview)
        self.listbox.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")
        self.listbox.bind("<Double-1>", lambda e: self._confirm())

        btn_frame = tk.Frame(self, bg=COLOR_BG)
        btn_frame.pack(fill="x", padx=14, pady=10)
        tk.Button(btn_frame, text="Cancel", command=self.destroy, bg=COLOR_PANEL, fg=COLOR_TEXT,
                  relief="flat", padx=12, pady=4).pack(side="right")
        tk.Button(btn_frame, text="Use Selected", command=self._confirm, bg=COLOR_ACCENT, fg=COLOR_SIDEBAR,
                  relief="flat", padx=12, pady=4, font=("Segoe UI", 10, "bold")).pack(side="right", padx=(0, 8))

        self._filtered = []
        self._refresh()

    def _refresh(self):
        query = self.search_var.get().strip().lower()
        self.listbox.delete(0, tk.END)
        self._filtered = [a for a in self.all_apps if query in a[0].lower()] if query else self.all_apps
        for name, _, _ in self._filtered:
            self.listbox.insert(tk.END, name)

    def _confirm(self):
        sel = self.listbox.curselection()
        if not sel:
            return
        name, command, _ = self._filtered[sel[0]]
        self.on_pick(name, command)
        self.destroy()


def _input_box_token(name, default, label, spec=""):
    """{{name:default|label|spec}}; the parts after the name are left out when empty (a spec needs a label slot)."""
    token = "{{" + name + (":" + default if default else "")
    if label or spec:
        token += "|" + label
    if spec:
        token += "|" + spec
    return token + "}}"


class InsertPlaceholderDialog(tk.Toplevel):
    """Small dialog for naming an input box before inserting {{name}} (or
    {{name:default}}) at the cursor in the command box."""
    def __init__(self, master, suggested_name):
        super().__init__(master)
        self.result = None
        self.title("Add Input Box")
        self.configure(bg=COLOR_BG)
        self.resizable(False, False)
        self.grab_set()

        tk.Label(self, text="Name", bg=COLOR_BG, fg=COLOR_SUBTEXT, font=FONT_SMALL, anchor="w"
                  ).pack(fill="x", padx=16, pady=(16, 0))
        self.name_var = tk.StringVar(value=suggested_name)
        name_entry = tk.Entry(self, textvariable=self.name_var, width=32, font=FONT_NORMAL, bg=COLOR_PANEL,
                               fg=COLOR_TEXT, insertbackground=COLOR_TEXT, relief="flat")
        name_entry.pack(fill="x", padx=16, pady=(2, 8))
        name_entry.bind("<Return>", lambda e: self._confirm())

        tk.Label(self, text="Question shown when you run it (optional), e.g. Which folder to back up?",
                 bg=COLOR_BG, fg=COLOR_SUBTEXT, font=FONT_SMALL, anchor="w").pack(fill="x", padx=16)
        self.label_var = tk.StringVar()
        label_entry = tk.Entry(self, textvariable=self.label_var, width=32, font=FONT_NORMAL, bg=COLOR_PANEL,
                               fg=COLOR_TEXT, insertbackground=COLOR_TEXT, relief="flat")
        label_entry.pack(fill="x", padx=16, pady=(2, 8))
        label_entry.bind("<Return>", lambda e: self._confirm())

        tk.Label(self, text="Kind of box", bg=COLOR_BG, fg=COLOR_SUBTEXT, font=FONT_SMALL, anchor="w"
                 ).pack(fill="x", padx=16)
        self.kind_var = tk.StringVar(value="Text")
        kind_box = ttk.Combobox(self, textvariable=self.kind_var, state="readonly", width=30,
                                values=["Text", "Choice (dropdown)", "Checkbox (adds a flag)", "File picker",
                                        "Folder picker"])
        kind_box.pack(fill="x", padx=16, pady=(2, 8))
        self.options_caption = tk.Label(self, text="", bg=COLOR_BG, fg=COLOR_SUBTEXT, font=FONT_SMALL, anchor="w")
        self.options_var = tk.StringVar()
        self.options_entry = tk.Entry(self, textvariable=self.options_var, width=32, font=FONT_NORMAL, bg=COLOR_PANEL,
                                      fg=COLOR_TEXT, insertbackground=COLOR_TEXT, relief="flat")
        kind_box.bind("<<ComboboxSelected>>", lambda e: self._show_options())

        self._default_entry_label = tk.Label(self, text="Default value (optional)", bg=COLOR_BG, fg=COLOR_SUBTEXT,
                                             font=FONT_SMALL, anchor="w")
        self._default_entry_label.pack(fill="x", padx=16)
        self.default_var = tk.StringVar()
        default_entry = tk.Entry(self, textvariable=self.default_var, width=32, font=FONT_NORMAL,
                                  bg=COLOR_PANEL, fg=COLOR_TEXT, insertbackground=COLOR_TEXT, relief="flat")
        default_entry.pack(fill="x", padx=16, pady=(2, 12))
        default_entry.bind("<Return>", lambda e: self._confirm())
        self._default_entry = default_entry

        btns = tk.Frame(self, bg=COLOR_BG)
        btns.pack(fill="x", padx=16, pady=(0, 16))
        tk.Button(btns, text="Cancel", command=self.destroy, bg=COLOR_PANEL, fg=COLOR_TEXT,
                  relief="flat", padx=12, pady=4).pack(side="right")
        tk.Button(btns, text="Insert", command=self._confirm, bg=COLOR_ACCENT, fg=COLOR_SIDEBAR,
                  relief="flat", font=("Segoe UI", 10, "bold"), padx=12, pady=4).pack(side="right", padx=(0, 8))

        name_entry.focus_set()
        name_entry.select_range(0, tk.END)

    def _show_options(self):
        kind = self.kind_var.get()
        self.options_caption.pack_forget()
        self.options_entry.pack_forget()
        captions = {"Choice (dropdown)": "The choices, separated by commas (e.g. night, day, auto)",
                    "Checkbox (adds a flag)": "The text to add when it is ticked (e.g. --dry-run)"}
        if kind in captions:
            self.options_caption.configure(text=captions[kind])
            self.options_caption.pack(fill="x", padx=16, before=self._default_entry_label)
            self.options_entry.pack(fill="x", padx=16, pady=(2, 8), before=self._default_entry_label)

    def _kind_spec(self):
        kind, options = self.kind_var.get(), self.options_var.get().strip()
        if kind.startswith("Choice"):
            return "choice:" + ",".join(o.strip() for o in options.split(",") if o.strip())
        if kind.startswith("Checkbox"):
            return "check:" + options
        if kind.startswith("File"):
            return "file"
        if kind.startswith("Folder"):
            return "folder"
        return ""

    def _confirm(self):
        name = self.name_var.get().strip()
        if not re.fullmatch(r"\w+", name or ""):
            messagebox.showwarning("Invalid name", "Use letters, numbers, and underscores only (no spaces).", parent=self)
            return
        bad = [c for c in "{}|" if c in self.label_var.get() or c in self.default_var.get()
               or c in self.options_var.get()]
        if bad:
            messagebox.showwarning("Invalid text", "The question, default and options can't contain { } or |.", parent=self)
            return
        spec = self._kind_spec()
        if spec in ("choice:", "check:"):
            messagebox.showwarning("Missing options", "Fill in the choices (or the flag) for this kind of box.", parent=self)
            return
        self.result = (name, self.default_var.get().strip(), self.label_var.get().strip(), spec)
        self.destroy()


# ---------------------------------------------------------------------------
# Add / Edit dialog
# ---------------------------------------------------------------------------
class EntryDialog(tk.Toplevel):
    def __init__(self, master, categories, entry=None):
        super().__init__(master)
        self.result = None
        self.categories = categories
        self.entry = entry
        self.entry_id = entry["id"] if entry else str(uuid.uuid4())
        self.routine = dict(entry.get("routine") or {}) if entry else {}

        self.title("Edit Entry" if entry else "Add Entry")
        self.configure(bg=COLOR_BG)
        self.resizable(True, True)
        self.transient(master)
        self.grab_set()
        self.bind("<Escape>", lambda e: self._cancel())

        scroll = ScrollableBody(self)
        scroll.pack(fill="both", expand=True)
        body = scroll.inner
        body.grid_columnconfigure(1, weight=1)

        pad = {"padx": 16, "pady": (10, 0)}

        def label(text):
            return tk.Label(body, text=text, bg=COLOR_BG, fg=COLOR_SUBTEXT, font=FONT_SMALL, anchor="w")

        # Name + icon row
        label("Icon").grid(row=0, column=0, sticky="w", **pad)
        label("Name").grid(row=0, column=1, sticky="w", **pad)

        self.icon_var = tk.StringVar(value=entry["icon"] if entry else DEFAULT_ICON)
        self.name_var = tk.StringVar(value=entry["name"] if entry else "")

        icon_row = tk.Frame(body, bg=COLOR_BG)
        icon_row.grid(row=1, column=0, sticky="w", padx=(16, 6))
        self.icon_label = tk.Label(icon_row, textvariable=self.icon_var, font=("Segoe UI", 16),
                                    bg=COLOR_PANEL, fg=COLOR_TEXT, width=2)
        self.icon_label.pack(side="left")
        tk.Button(icon_row, text="\U0001F600", font=("Segoe UI", 10), command=self._open_emoji_picker,
                  bg=COLOR_ACCENT_DIM, fg=COLOR_TEXT, relief="flat", width=2).pack(side="left", padx=(4, 0))

        name_entry = tk.Entry(body, textvariable=self.name_var, width=32, font=FONT_NORMAL,
                               bg=COLOR_PANEL, fg=COLOR_TEXT, insertbackground=COLOR_TEXT, relief="flat")
        name_entry.grid(row=1, column=1, sticky="we", padx=(0, 16))

        # Type
        self.type_var = tk.StringVar(value=entry["entry_type"] if entry else "command")
        label("Type").grid(row=2, column=0, columnspan=2, sticky="w", **pad)

        type_frame = tk.Frame(body, bg=COLOR_BG)
        type_frame.grid(row=3, column=0, columnspan=2, sticky="w", padx=16)
        tk.Radiobutton(type_frame, text="Command / Script", variable=self.type_var, value="command",
                        bg=COLOR_BG, fg=COLOR_TEXT, selectcolor=COLOR_PANEL, activebackground=COLOR_BG,
                        activeforeground=COLOR_TEXT, font=FONT_SMALL, command=self._sync_command_widget
                        ).pack(side="left")
        tk.Radiobutton(type_frame, text=program_type_label(), variable=self.type_var, value="appimage",
                        bg=COLOR_BG, fg=COLOR_TEXT, selectcolor=COLOR_PANEL, activebackground=COLOR_BG,
                        activeforeground=COLOR_TEXT, font=FONT_SMALL, command=self._sync_command_widget
                        ).pack(side="left", padx=(12, 0))
        tk.Radiobutton(type_frame, text="Routine (no code)", variable=self.type_var, value="routine",
                        bg=COLOR_BG, fg=COLOR_TEXT, selectcolor=COLOR_PANEL, activebackground=COLOR_BG,
                        activeforeground=COLOR_TEXT, font=FONT_SMALL, command=self._sync_command_widget
                        ).pack(side="left", padx=(12, 0))
        tk.Button(type_frame, text="Pick Installed App", command=self._open_app_picker,
                  bg=COLOR_ACCENT_DIM, fg=COLOR_TEXT, relief="flat", font=FONT_SMALL, padx=8
                  ).pack(side="left", padx=(16, 0))

        # Command (multiline text box)
        self.path_label_var = tk.StringVar(value="Command (supports multiple lines)")
        tk.Label(body, textvariable=self.path_label_var, bg=COLOR_BG, fg=COLOR_SUBTEXT,
                 font=FONT_SMALL, anchor="w").grid(row=4, column=0, columnspan=2, sticky="w", padx=16, pady=(10, 0))

        cmd_frame = tk.Frame(body, bg=COLOR_BG)
        cmd_frame.grid(row=5, column=0, columnspan=2, sticky="we", padx=16)
        self.command_text = tk.Text(cmd_frame, width=46, height=6, font=FONT_MONO, bg=COLOR_PANEL,
                                     fg=COLOR_TEXT, insertbackground=COLOR_TEXT, relief="flat", wrap="none",
                                     undo=True)
        self.command_text.pack(side="left", fill="both", expand=True)
        cmd_scroll = ttk.Scrollbar(cmd_frame, orient="vertical", command=self.command_text.yview)
        self.command_text.configure(yscrollcommand=cmd_scroll.set)
        cmd_scroll.pack(side="left", fill="y")
        if entry:
            self.command_text.insert("1.0", entry["command"])

        cfg = _load_config()
        self._placeholder_shortcut = cfg.get("insert_placeholder_tkbind", "<Control-i>")
        self._placeholder_shortcut_display = cfg.get("insert_placeholder_display", "Ctrl+I")
        self.command_text.bind(self._placeholder_shortcut, self._add_input_box_event)

        browse_frame = tk.Frame(body, bg=COLOR_BG)
        browse_frame.grid(row=6, column=0, columnspan=2, sticky="w", padx=16, pady=(4, 0))
        tk.Button(browse_frame, text="Browse for file...", command=self._browse_command, bg=COLOR_PANEL,
                  fg=COLOR_TEXT, relief="flat", font=FONT_SMALL, padx=8).pack(side="left")
        tk.Button(browse_frame, text="\u24D8 Automation", command=lambda: AutomationHelpDialog(self),
                  bg=COLOR_PANEL, fg=COLOR_ACCENT, relief="flat", font=FONT_SMALL, padx=8
                  ).pack(side="left", padx=(6, 0))
        tk.Button(browse_frame, text="+ Add Input Box", command=self._add_input_box, bg=COLOR_PANEL,
                  fg=COLOR_TEXT, relief="flat", font=FONT_SMALL, padx=8).pack(side="left", padx=(6, 0))
        tk.Label(browse_frame, text=".sh / .bat / .ps1 / .py files auto-run with the right interpreter",
                  bg=COLOR_BG, fg=COLOR_SUBTEXT, font=("Segoe UI", 8)).pack(side="left", padx=(8, 0))

        tk.Label(body, text=f"Tip: type {{{{name}}}} or {{{{name:default}}}} yourself, click \"+ Add Input Box\", "
                             f"or press {self._placeholder_shortcut_display} in the command box \u2014 all three "
                             f"prompt for a value each time you run this (e.g. git commit -m \"{{{{message:update}}}}\")",
                  bg=COLOR_BG, fg=COLOR_SUBTEXT, font=("Segoe UI", 8), wraplength=420, justify="left"
                  ).grid(row=7, column=0, columnspan=2, sticky="w", padx=16, pady=(4, 0))

        # Web routine (replaces the command box when that type is chosen)
        self.routine_frame = tk.Frame(body, bg=COLOR_BG)
        self.routine_frame.grid(row=4, column=0, columnspan=2, rowspan=4, sticky="we", padx=16, pady=(10, 0))
        self.routine_summary_var = tk.StringVar()
        tk.Label(self.routine_frame, textvariable=self.routine_summary_var, bg=COLOR_BG, fg=COLOR_TEXT,
                 font=FONT_NORMAL, justify="left", anchor="w", wraplength=420).pack(anchor="w")
        tk.Button(self.routine_frame, text="Edit steps...", command=self._edit_routine, bg=COLOR_ACCENT_DIM,
                  fg=COLOR_TEXT, relief="flat", font=FONT_NORMAL, padx=12, pady=4).pack(anchor="w", pady=(6, 0))
        tk.Button(self.routine_frame, text="\u25CF Record a website...", command=lambda: self._edit_routine(True),
                  bg=COLOR_PANEL, fg=COLOR_RED, relief="flat", font=FONT_NORMAL, padx=12, pady=4
                  ).pack(anchor="w", pady=(4, 0))
        tk.Label(self.routine_frame,
                 text="Build a list of steps for a website or a desktop program (open, click, type, wait, press keys) with simple forms, or record them. "
                      "Command Vault turns it into a script and runs it like any entry, including on a schedule "
                      "or at startup. Each step can have a fallback if something isn't found.",
                 bg=COLOR_BG, fg=COLOR_SUBTEXT, font=("Segoe UI", 8), wraplength=420, justify="left"
                 ).pack(anchor="w", pady=(6, 0))
        self._cmd_widgets = [w for r in (4, 5, 6, 7) for w in body.grid_slaves(row=r) if w is not self.routine_frame]

        # Working directory
        label("Working Directory (optional)").grid(row=8, column=0, columnspan=2, sticky="w", **pad)
        wd_frame = tk.Frame(body, bg=COLOR_BG)
        wd_frame.grid(row=9, column=0, columnspan=2, sticky="we", padx=16)
        self.wd_var = tk.StringVar(value=entry["working_dir"] if entry else "")
        tk.Entry(wd_frame, textvariable=self.wd_var, width=38, font=FONT_NORMAL, bg=COLOR_PANEL, fg=COLOR_TEXT,
                  insertbackground=COLOR_TEXT, relief="flat").pack(side="left", fill="x", expand=True)
        tk.Button(wd_frame, text="Browse", command=self._browse_dir, bg=COLOR_ACCENT_DIM, fg=COLOR_TEXT,
                  relief="flat", font=FONT_SMALL, padx=8).pack(side="left", padx=(6, 0))

        # Category
        label("Category").grid(row=10, column=0, columnspan=2, sticky="w", **pad)
        self.category_var = tk.StringVar(value=entry["category"] if entry else (categories[0] if categories else UNCATEGORIZED))
        cat_values = categories if categories else [UNCATEGORIZED]
        self.category_combo = ttk.Combobox(body, textvariable=self.category_var, values=cat_values, width=34,
                                            font=FONT_NORMAL)
        self.category_combo.grid(row=11, column=0, columnspan=2, sticky="we", padx=16)

        # Run mode
        label("Run Mode").grid(row=12, column=0, columnspan=2, sticky="w", **pad)
        self.mode_var = tk.StringVar(value=entry["run_mode"] if entry else "terminal")
        mode_frame = tk.Frame(body, bg=COLOR_BG)
        mode_frame.grid(row=13, column=0, columnspan=2, sticky="w", padx=16, pady=(0, 4))
        tk.Radiobutton(mode_frame, text="Open in Terminal", variable=self.mode_var, value="terminal",
                        bg=COLOR_BG, fg=COLOR_TEXT, selectcolor=COLOR_PANEL, activebackground=COLOR_BG,
                        activeforeground=COLOR_TEXT, font=FONT_SMALL).pack(side="left")
        tk.Radiobutton(mode_frame, text="Run Silently (no window)", variable=self.mode_var, value="silent",
                        bg=COLOR_BG, fg=COLOR_TEXT, selectcolor=COLOR_PANEL, activebackground=COLOR_BG,
                        activeforeground=COLOR_TEXT, font=FONT_SMALL).pack(side="left", padx=(12, 0))

        # Autostart
        self.autostart_var = tk.BooleanVar(
            value=entry_autostart_enabled(entry["id"]) if entry else False
        )
        sec_start = CollapsibleSection(body, "Startup", "On" if self.autostart_var.get() else "Off")
        sec_start.grid(row=14, column=0, columnspan=2, sticky="we", padx=16, pady=(6, 0))
        self.autostart_var.trace_add("write", lambda *_: sec_start.set_summary("On" if self.autostart_var.get() else "Off"))
        autostart_frame = sec_start.content
        tk.Checkbutton(autostart_frame, text="Run this automatically when the computer starts",
                        variable=self.autostart_var, bg=COLOR_BG, fg=COLOR_TEXT, selectcolor=COLOR_PANEL,
                        activebackground=COLOR_BG, activeforeground=COLOR_TEXT, font=FONT_SMALL
                        ).pack(anchor="w")
        tk.Label(autostart_frame,
                 text="Runs on its own via the OS startup mechanism \u2014 works even if Command Vault isn't set to autostart.",
                 bg=COLOR_BG, fg=COLOR_SUBTEXT, font=("Segoe UI", 8), wraplength=380, justify="left"
                 ).pack(anchor="w")

        # Scheduled run (daily, or on chosen weekdays, at a specific time)
        self.schedule_enabled_var = tk.BooleanVar(
            value=entry.get("schedule_enabled", False) if entry else False
        )
        e = entry or {}
        self.schedule_mode_var = tk.StringVar(value=e.get("schedule_mode") or schedule_spec.MODE_TIMES)
        self.schedule_times_var = tk.StringVar(
            value=", ".join(schedule_spec.entry_times(e)) or "09:00")
        interval = int(e.get("schedule_interval") or 0)
        if interval >= 60 and interval % 60 == 0:
            self.schedule_interval_var, self.schedule_unit_var = tk.StringVar(value=str(interval // 60)), tk.StringVar(value="hours")
        else:
            self.schedule_interval_var, self.schedule_unit_var = tk.StringVar(value=str(interval or 30)), tk.StringVar(value="minutes")
        self.schedule_wstart_var = tk.StringVar(value=e.get("schedule_window_start", ""))
        self.schedule_wend_var = tk.StringVar(value=e.get("schedule_window_end", ""))
        existing_days = set(entry.get("schedule_days") or []) if entry else set()
        self.schedule_day_vars = {d: tk.BooleanVar(value=(d in existing_days)) for d in SCHEDULE_WEEKDAYS}

        sec_sched = CollapsibleSection(body, "Schedule", "")
        sec_sched.grid(row=15, column=0, columnspan=2, sticky="we", padx=16, pady=(6, 0))

        def _sched_summary(*_):
            if not self.schedule_enabled_var.get():
                sec_sched.set_summary("Off")
                return
            days = [d for d in SCHEDULE_WEEKDAYS if self.schedule_day_vars[d].get()]
            fields, error = self._schedule_fields()
            what = "check the times" if error else schedule_spec.summary(fields)
            sec_sched.set_summary(f"{what}, " + (", ".join(days) if days else "every day"))
        for v in [self.schedule_enabled_var, self.schedule_mode_var, self.schedule_times_var,
                  self.schedule_interval_var, self.schedule_unit_var, self.schedule_wstart_var,
                  self.schedule_wend_var, *self.schedule_day_vars.values()]:
            v.trace_add("write", _sched_summary)
        _sched_summary()
        schedule_frame = sec_sched.content
        tk.Checkbutton(schedule_frame, text="Run on a schedule", variable=self.schedule_enabled_var,
                        bg=COLOR_BG, fg=COLOR_TEXT, selectcolor=COLOR_PANEL, activebackground=COLOR_BG,
                        activeforeground=COLOR_TEXT, font=FONT_SMALL).pack(anchor="w")

        def _entry(parent, var, width):
            return tk.Entry(parent, textvariable=var, width=width, font=FONT_NORMAL, bg=COLOR_PANEL,
                            fg=COLOR_TEXT, insertbackground=COLOR_TEXT, relief="flat")

        def _radio(text, value):
            return tk.Radiobutton(schedule_frame, text=text, variable=self.schedule_mode_var, value=value,
                                  bg=COLOR_BG, fg=COLOR_TEXT, selectcolor=COLOR_PANEL, activebackground=COLOR_BG,
                                  activeforeground=COLOR_TEXT, font=FONT_SMALL, command=lambda: _show_mode())

        times_anchor = _radio("At these times each day", schedule_spec.MODE_TIMES)
        times_anchor.pack(anchor="w", pady=(4, 0))
        times_row = tk.Frame(schedule_frame, bg=COLOR_BG)
        tk.Label(times_row, text="Times (24h, separated by commas):", bg=COLOR_BG, fg=COLOR_SUBTEXT,
                 font=FONT_SMALL).pack(side="left")
        _entry(times_row, self.schedule_times_var, 22).pack(side="left", padx=(6, 0))

        _radio("Repeat every...", schedule_spec.MODE_INTERVAL).pack(anchor="w", pady=(6, 0))
        interval_box = tk.Frame(schedule_frame, bg=COLOR_BG)
        interval_row = tk.Frame(interval_box, bg=COLOR_BG)
        interval_row.pack(anchor="w")
        _entry(interval_row, self.schedule_interval_var, 5).pack(side="left")
        ttk.Combobox(interval_row, textvariable=self.schedule_unit_var, values=["minutes", "hours"],
                     state="readonly", width=8).pack(side="left", padx=(6, 0))
        window_row = tk.Frame(interval_box, bg=COLOR_BG)
        window_row.pack(anchor="w", pady=(4, 0))
        tk.Label(window_row, text="Only between (optional):", bg=COLOR_BG, fg=COLOR_SUBTEXT,
                 font=FONT_SMALL).pack(side="left")
        _entry(window_row, self.schedule_wstart_var, 6).pack(side="left", padx=(6, 4))
        tk.Label(window_row, text="and", bg=COLOR_BG, fg=COLOR_SUBTEXT, font=FONT_SMALL).pack(side="left")
        _entry(window_row, self.schedule_wend_var, 6).pack(side="left", padx=(4, 0))
        tk.Label(interval_box, text=f"{schedule_spec.interval_help()}. The shortest possible step is one "
                 "minute (the system scheduler can't do seconds). On Windows the weekday boxes don't apply to repeats.",
                 bg=COLOR_BG, fg=COLOR_SUBTEXT, font=("Segoe UI", 8), wraplength=380, justify="left"
                 ).pack(anchor="w", pady=(4, 0))

        def _show_mode():
            if self.schedule_mode_var.get() == schedule_spec.MODE_INTERVAL:
                times_row.pack_forget()
                interval_box.pack(anchor="w", padx=(18, 0))
            else:
                interval_box.pack_forget()
                times_row.pack(anchor="w", padx=(18, 0), after=times_anchor)
        _show_mode()

        days_row = tk.Frame(schedule_frame, bg=COLOR_BG)
        days_row.pack(anchor="w", pady=(4, 0))
        for d in SCHEDULE_WEEKDAYS:
            tk.Checkbutton(days_row, text=d, variable=self.schedule_day_vars[d], bg=COLOR_BG, fg=COLOR_TEXT,
                            selectcolor=COLOR_PANEL, activebackground=COLOR_BG, activeforeground=COLOR_TEXT,
                            font=("Segoe UI", 8)).pack(side="left")

        tk.Label(schedule_frame,
                 text="Leave all days unchecked to run every day. Runs via the OS scheduler \u2014 works even "
                      "if Command Vault isn't open \u2014 and always runs silently in the background, "
                      "regardless of Run Mode above (there's no terminal to open at an unattended run).",
                 bg=COLOR_BG, fg=COLOR_SUBTEXT, font=("Segoe UI", 8), wraplength=380, justify="left"
                 ).pack(anchor="w", pady=(4, 0))

        # Persistent browser profile (for Playwright/Selenium bot scripts)
        self.browser_profile_var = tk.BooleanVar(
            value=bool(entry.get("browser_profile", False)) if entry else False
        )
        self.browser_profile_dir_var = tk.StringVar(
            value=entry.get("browser_profile_dir", "") if entry else ""
        )
        sec_bp = CollapsibleSection(body, "Stay logged in (browser profile)", "")
        sec_bp.grid(row=16, column=0, columnspan=2, sticky="we", padx=16, pady=(6, 0))
        self.browser_profile_var.trace_add("write", lambda *_: sec_bp.set_summary(
            "On" if self.browser_profile_var.get() else "Off"))
        sec_bp.set_summary("On" if self.browser_profile_var.get() else "Off")
        bp_frame = sec_bp.content
        tk.Label(bp_frame, text="A browser profile is a private folder where a bot's browser keeps its cookies "
                                "and logins, like a separate user in Chrome. Turn this on so a bot or web routine "
                                "stays logged in between runs instead of logging in every time.",
                 bg=COLOR_BG, fg=COLOR_SUBTEXT, font=("Segoe UI", 8), wraplength=380, justify="left"
                 ).pack(anchor="w", pady=(0, 4))
        tk.Checkbutton(bp_frame, text="Keep the bot logged in between runs",
                        variable=self.browser_profile_var, bg=COLOR_BG, fg=COLOR_TEXT, selectcolor=COLOR_PANEL,
                        activebackground=COLOR_BG, activeforeground=COLOR_TEXT, font=FONT_SMALL
                        ).pack(anchor="w")
        bp_row = tk.Frame(bp_frame, bg=COLOR_BG)
        bp_row.pack(anchor="w", fill="x", pady=(2, 0))
        tk.Label(bp_row, text="Folder:", bg=COLOR_BG, fg=COLOR_SUBTEXT, font=FONT_SMALL).pack(side="left")
        tk.Entry(bp_row, textvariable=self.browser_profile_dir_var, width=30, font=FONT_NORMAL, bg=COLOR_PANEL,
                  fg=COLOR_TEXT, insertbackground=COLOR_TEXT, relief="flat").pack(side="left", padx=(6, 0))
        tk.Button(bp_row, text="Browse", command=self._browse_browser_profile, bg=COLOR_ACCENT_DIM, fg=COLOR_TEXT,
                  relief="flat", font=FONT_SMALL, padx=8).pack(side="left", padx=(6, 0))
        tk.Button(bp_row, text="Reset", command=self._reset_browser_profile, bg=COLOR_PANEL, fg=COLOR_RED,
                  relief="flat", font=FONT_SMALL, padx=8).pack(side="left", padx=(6, 0))
        tk.Label(bp_frame,
                 text=f"Leave the folder blank for an automatic one. Your script gets its path in the "
                      f"{BROWSER_PROFILE_ENV} environment variable \u2014 pass it to Playwright's "
                      f"launch_persistent_context() to stay logged in between runs. The folder holds login "
                      f"cookies, so treat it like a password. Reset deletes it (logs the bot out).",
                 bg=COLOR_BG, fg=COLOR_SUBTEXT, font=("Segoe UI", 8), wraplength=380, justify="left"
                 ).pack(anchor="w", pady=(4, 0))

        # Administrator rights (sudo) -- Linux/macOS only
        self.admin_var = tk.StringVar(value=entry.get("admin_mode", ADMIN_OFF) if entry else ADMIN_OFF)
        if supports_admin():
            sec_admin = CollapsibleSection(body, "Administrator rights", "")
            sec_admin.grid(row=17, column=0, columnspan=2, sticky="we", padx=16, pady=(6, 0))
            names = {ADMIN_OFF: "Off", ADMIN_ASK: "Ask each run", ADMIN_REMEMBER: "Approved once"}
            self.admin_var.trace_add("write", lambda *_: sec_admin.set_summary(names.get(self.admin_var.get(), "")))
            sec_admin.set_summary(names.get(self.admin_var.get(), ""))
            admin_frame = sec_admin.content
            for value, text in admin_choice_labels():
                tk.Radiobutton(admin_frame, text=text, value=value, variable=self.admin_var, bg=COLOR_BG,
                               fg=COLOR_TEXT, selectcolor=COLOR_PANEL, activebackground=COLOR_BG,
                               activeforeground=COLOR_TEXT, font=FONT_SMALL).pack(anchor="w")
            tk.Label(admin_frame,
                     text=("\"Don't ask\" asks Windows for permission once when you save; after that this exact "
                           "command runs elevated without a prompt (its window is separate and its output isn't "
                           "captured). Nothing is stored. Scheduled and boot runs need this option."
                           if is_windows() else
                           "\"Don't ask\" installs a rule through your system's own password prompt when you "
                           "save: only the exact sudo commands written in this entry (or its script) run without "
                           "a password. Nothing is stored. Scheduled and boot runs need this option."),
                     bg=COLOR_BG, fg=COLOR_SUBTEXT, font=("Segoe UI", 8), wraplength=380, justify="left"
                     ).pack(anchor="w", pady=(4, 0))

        # AI access (Model Context Protocol server)
        self.ai_var = tk.BooleanVar(value=bool(entry.get("ai_allowed", False)) if entry else False)
        sec_ai = CollapsibleSection(body, "AI assistants and other programs", "")
        sec_ai.grid(row=19, column=0, columnspan=2, sticky="we", padx=16, pady=(6, 10))
        self.api_var = tk.BooleanVar(value=bool(entry.get("api_allowed", False)) if entry else False)

        def show_access(*_):
            names = [n for n, v in (("AI", self.ai_var), ("API", self.api_var)) if v.get()]
            sec_ai.set_summary(" + ".join(names) + " allowed" if names else "Off")
        self.ai_var.trace_add("write", show_access)
        self.api_var.trace_add("write", show_access)
        show_access()
        tk.Checkbutton(sec_ai.content, text="Let AI assistants run this entry (through the MCP server)",
                       variable=self.ai_var, bg=COLOR_BG, fg=COLOR_TEXT, selectcolor=COLOR_PANEL,
                       activebackground=COLOR_BG, activeforeground=COLOR_TEXT, font=FONT_SMALL).pack(anchor="w")
        tk.Label(sec_ai.content,
                 text="Off by default. Only entries you tick here are visible to an AI assistant connected via "
                      "\"command-vault --mcp\" (see Settings). It can run them and read their output, never edit "
                      "or delete anything. Entries with administrator rights are never exposed. Every AI run is "
                      "logged to mcp-log.txt.",
                 bg=COLOR_BG, fg=COLOR_SUBTEXT, font=("Segoe UI", 8), wraplength=380, justify="left"
                 ).pack(anchor="w", pady=(4, 0))
        tk.Checkbutton(sec_ai.content, text="Let other programs run this entry (through the local API)",
                       variable=self.api_var, bg=COLOR_BG, fg=COLOR_TEXT, selectcolor=COLOR_PANEL,
                       activebackground=COLOR_BG, activeforeground=COLOR_TEXT, font=FONT_SMALL
                       ).pack(anchor="w", pady=(8, 0))
        tk.Label(sec_ai.content,
                 text="Off by default. Works only while you run \"command-vault --api\", only from this computer, "
                      "and only with your secret token.",
                 bg=COLOR_BG, fg=COLOR_SUBTEXT, font=("Segoe UI", 8), wraplength=380, justify="left"
                 ).pack(anchor="w", pady=(4, 0))

        # Launch shortcut (optional, needs pynput)
        self.entry_hotkey_pynput = entry.get("hotkey_pynput", "") if entry else ""
        self.entry_hotkey_display_var = tk.StringVar(
            value=(entry.get("hotkey_display") or "Not set") if entry else "Not set"
        )
        if HAVE_PYNPUT:
            sec_hk = CollapsibleSection(body, "Launch shortcut", "")
            sec_hk.grid(row=18, column=0, columnspan=2, sticky="we", padx=16, pady=(6, 10))
            self.entry_hotkey_display_var.trace_add("write", lambda *_: sec_hk.set_summary(
                self.entry_hotkey_display_var.get() if self.entry_hotkey_pynput else "Not set"))
            sec_hk.set_summary(self.entry_hotkey_display_var.get() if self.entry_hotkey_pynput else "Not set")
            hotkey_frame = sec_hk.content
            row = tk.Frame(hotkey_frame, bg=COLOR_BG)
            row.pack(anchor="w", pady=(2, 0))
            tk.Label(row, textvariable=self.entry_hotkey_display_var, bg=COLOR_PANEL, fg=COLOR_ACCENT,
                     font=("Segoe UI", 10, "bold"), padx=8, pady=3).pack(side="left")
            tk.Button(row, text="Record...", command=self._record_entry_hotkey, bg=COLOR_ACCENT_DIM,
                      fg=COLOR_TEXT, relief="flat", font=FONT_SMALL, padx=8, pady=3).pack(side="left", padx=(6, 0))
            tk.Button(row, text="Clear", command=self._clear_entry_hotkey, bg=COLOR_PANEL, fg=COLOR_RED,
                      relief="flat", font=FONT_SMALL, padx=8, pady=3).pack(side="left", padx=(6, 0))
            tk.Label(hotkey_frame, text="Runs this specific command from anywhere, even with Command Vault "
                                         "closed \u2014 needs an X11 session on Linux.",
                     bg=COLOR_BG, fg=COLOR_SUBTEXT, font=("Segoe UI", 8), wraplength=380, justify="left"
                     ).pack(anchor="w", pady=(2, 0))
            buttons_row = 18
        else:
            buttons_row = 17

        # Buttons
        btn_frame = tk.Frame(scroll.footer, bg=COLOR_BG)
        btn_frame.pack(fill="x", padx=16, pady=(6, 12))
        tk.Button(btn_frame, text="Cancel", command=self._cancel, bg=COLOR_PANEL, fg=COLOR_TEXT,
                  relief="flat", font=FONT_NORMAL, padx=14, pady=4).pack(side="right")
        tk.Button(btn_frame, text="Save", command=self._save, bg=COLOR_ACCENT, fg=COLOR_SIDEBAR,
                  relief="flat", font=("Segoe UI", 10, "bold"), padx=14, pady=4).pack(side="right", padx=(0, 8))

        self._sync_command_widget()
        name_entry.focus_set()
        fit_dialog(self, master)

    def _record_entry_hotkey(self):
        dialog = HotkeyRecorderDialog(self)
        self.wait_window(dialog)
        if not dialog.result:
            return
        display_string, pynput_string, _tk_bind_string = dialog.result

        conflicts = self.master._all_used_hotkeys(exclude_pynput=self.entry_hotkey_pynput or None)
        if pynput_string in conflicts:
            messagebox.showwarning("Already in use", f"{display_string} is already assigned to "
                                                        f"{conflicts[pynput_string]}. Pick a different combo.", parent=self)
            return

        self.entry_hotkey_pynput = pynput_string
        self.entry_hotkey_display_var.set(display_string)

    def _clear_entry_hotkey(self):
        self.entry_hotkey_pynput = ""
        self.entry_hotkey_display_var.set("Not set")

    def _edit_routine(self, start_recording=False):
        name = self.name_var.get().strip() or "routine"
        probe = {"id": self.entry_id, "browser_profile": True,
                 "browser_profile_dir": self.browser_profile_dir_var.get()}
        dialog = RoutineDialog(self, self.entry_id, name, self.routine, profile_dir=browser_profile_path(probe),
                               start_recording=start_recording)
        self.wait_window(dialog)
        if dialog.result:
            self.routine = dialog.result
            self._update_routine_summary()

    def _update_routine_summary(self):
        n = len(self.routine.get("steps", []))
        self.routine_summary_var.set(f"{n} step{'s' if n != 1 else ''} set up." if n else "No steps yet.")

    def _sync_command_widget(self):
        is_routine = self.type_var.get() == "routine"
        if is_routine:
            for w in self._cmd_widgets:
                w.grid_remove()
            self.routine_frame.grid()
            self._update_routine_summary()
            if self.mode_var.get() == "terminal":
                self.mode_var.set("silent")
            return
        self.routine_frame.grid_remove()
        for w in self._cmd_widgets:
            w.grid()
        if self.type_var.get() == "appimage":
            self.path_label_var.set(program_path_hint())
        else:
            self.path_label_var.set("Command (supports multiple lines)")

    def _open_emoji_picker(self):
        EmojiPicker(self, self._set_icon)

    def _set_icon(self, emoji):
        self.icon_var.set(emoji)

    def _open_app_picker(self):
        AppPicker(self, self._apply_picked_app)

    def _apply_picked_app(self, name, command):
        if not self.name_var.get().strip():
            self.name_var.set(name)
        self.command_text.delete("1.0", tk.END)
        self.command_text.insert("1.0", command)
        self.type_var.set("command")
        self.mode_var.set("silent")
        self._sync_command_widget()

    def _browse_command(self):
        if self.type_var.get() == "appimage" and is_mac():
            path = filedialog.askdirectory(parent=self, title="Select an app (.app)", initialdir="/Applications")
            if not path:
                path = filedialog.askopenfilename(parent=self, title="Or select a program file")
        else:
            path = filedialog.askopenfilename(parent=self, title="Select a script or program")
        if path:
            self.command_text.delete("1.0", tk.END)
            self.command_text.insert("1.0", path)
            if looks_like_program(path):
                self.type_var.set("appimage")
                self._sync_command_widget()

    def _schedule_fields(self):
        """(fields, error) for what the schedule boxes currently say."""
        if self.schedule_mode_var.get() == schedule_spec.MODE_INTERVAL:
            try:
                number = int(self.schedule_interval_var.get().strip())
            except ValueError:
                return {}, "The repeat interval must be a whole number."
            minutes = number * (60 if self.schedule_unit_var.get() == "hours" else 1)
            return schedule_spec.make_spec(schedule_spec.MODE_INTERVAL, "", minutes,
                                           self.schedule_wstart_var.get(), self.schedule_wend_var.get())
        return schedule_spec.make_spec(schedule_spec.MODE_TIMES, self.schedule_times_var.get())

    def _add_input_box_event(self, event=None):
        self._add_input_box()
        return "break"

    def _add_input_box(self):
        existing_names = {n for n, _ in extract_placeholders(self.command_text.get("1.0", "end-1c"))}
        suggested = "value"
        i = 2
        while suggested in existing_names:
            suggested = f"value{i}"
            i += 1

        dialog = InsertPlaceholderDialog(self, suggested)
        self.wait_window(dialog)
        if not dialog.result:
            return
        name, default, label, spec = dialog.result
        token = _input_box_token(name, default, label, spec)
        self.command_text.insert(tk.INSERT, token)
        self.command_text.focus_set()

    def _browse_dir(self):
        path = filedialog.askdirectory(parent=self, title="Select working directory")
        if path:
            self.wd_var.set(path)

    def _browse_browser_profile(self):
        path = filedialog.askdirectory(parent=self, title="Select browser profile folder")
        if path:
            self.browser_profile_dir_var.set(path)

    def _reset_browser_profile(self):
        """Deletes this entry's profile folder (all saved logins). Uses the
        values currently in the dialog, so it works before Save too."""
        probe = {
            "id": self.entry["id"] if self.entry else "",
            "browser_profile": True,
            "browser_profile_dir": self.browser_profile_dir_var.get(),
        }
        if not probe["id"] and not probe["browser_profile_dir"].strip():
            messagebox.showinfo("Browser profile", "Nothing to reset yet \u2014 save this entry first.", parent=self)
            return
        path = browser_profile_path(probe)
        if not os.path.isdir(path):
            messagebox.showinfo("Browser profile", "No saved profile exists yet.", parent=self)
            return
        if not messagebox.askyesno(
                "Reset browser profile",
                f"Delete everything in this folder?\n\n{path}\n\nThe bot will have to log in again.",
                parent=self):
            return
        try:
            shutil.rmtree(path)
        except OSError as e:
            messagebox.showerror("Couldn't reset profile", str(e), parent=self)

    def _cancel(self):
        self.result = None
        self.destroy()

    def _save(self):
        name = self.name_var.get().strip()
        command = self.command_text.get("1.0", "end-1c").strip("\n")
        is_routine = self.type_var.get() == "routine"
        if is_routine:
            error = rt.validate_steps(self.routine.get("steps", []))
            if not name or error:
                messagebox.showwarning("Missing info", "A name is required." if not name else error, parent=self)
                return
            try:
                rt.write_script(self.entry_id, name, self.routine)
            except OSError as e:
                messagebox.showerror("Couldn't save the routine", str(e), parent=self)
                return
            command = rt.routine_command(self.entry_id)
        elif not name or not command.strip():
            messagebox.showwarning("Missing info", "Name and Command/Path are both required.", parent=self)
            return
        admin_mode = self.admin_var.get() if supports_admin() else ADMIN_OFF
        if admin_mode == ADMIN_REMEMBER:
            plan = plan_admin({"command": command})
            if plan["problems"]:
                messagebox.showwarning("Can't allow these commands without a password",
                                       "\n\n".join(plan["problems"]), parent=self)
                return
        category = self.category_var.get().strip() or UNCATEGORIZED
        icon = self.icon_var.get().strip() or DEFAULT_ICON

        schedule_enabled = bool(self.schedule_enabled_var.get())
        schedule_fields, schedule_error = self._schedule_fields()
        if schedule_enabled and schedule_error:
            messagebox.showwarning("Schedule", schedule_error, parent=self)
            return
        if schedule_error:  # off anyway: keep the defaults instead of the half-typed values
            schedule_fields, _ = schedule_spec.make_spec(schedule_spec.MODE_TIMES, "09:00")
        schedule_days = [d for d in SCHEDULE_WEEKDAYS if self.schedule_day_vars[d].get()]

        self.result = {
            "id": self.entry_id,
            "name": name,
            "command": command,
            "working_dir": self.wd_var.get().strip(),
            "run_mode": self.mode_var.get(),
            "entry_type": self.type_var.get(),
            "category": category,
            "icon": icon,
            "autostart": bool(self.autostart_var.get()),
            "hotkey_display": self.entry_hotkey_display_var.get() if self.entry_hotkey_pynput else "",
            "hotkey_pynput": self.entry_hotkey_pynput,
            "schedule_enabled": schedule_enabled,
            "schedule_days": schedule_days,
            **schedule_fields,
            "browser_profile": bool(self.browser_profile_var.get()) or (is_routine and self.routine.get("kind", "web") == "web"),
            "routine": self.routine if is_routine else {},
            "browser_profile_dir": self.browser_profile_dir_var.get().strip(),
            "ai_allowed": bool(self.ai_var.get()),
            "api_allowed": bool(self.api_var.get()),
            "admin_mode": admin_mode,
            "admin_rule_hash": self.entry.get("admin_rule_hash", "") if self.entry else "",
        }
        self.destroy()


# ---------------------------------------------------------------------------
