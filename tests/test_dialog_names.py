"""Guards against a dialog method accidentally overriding a tkinter internal
(e.g. a method named _setup breaks Toplevel construction). Needs tkinter but no display."""
import ast
import glob
import os
import sys
import tkinter as tk

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from cmdvault import (automation_help_dialog, bulk_dialog, entry_dialog, feedback_dialog, routine_dialog,
                      scrollframe, settings_dialog)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ALLOWED = {"__init__", "__module__", "__qualname__", "__doc__", "__dict__", "__weakref__", "destroy"}


def _tk_names(base):
    names = set()
    for klass in base.__mro__:
        names.update(vars(klass))
    return names


def test_no_dialog_overrides_tkinter_internals():
    checks = [(entry_dialog.EntryDialog, tk.Toplevel), (entry_dialog.EmojiPicker, tk.Toplevel),
              (entry_dialog.AppPicker, tk.Toplevel), (routine_dialog.RoutineDialog, tk.Toplevel),
              (routine_dialog.StepDialog, tk.Toplevel), (settings_dialog.SettingsDialog, tk.Toplevel),
              (feedback_dialog.FeedbackDialog, tk.Toplevel), (bulk_dialog.BulkAddDialog, tk.Toplevel),
              (automation_help_dialog.AutomationHelpDialog, tk.Toplevel),
              (scrollframe.ScrollableBody, tk.Frame), (scrollframe.CollapsibleSection, tk.Frame)]
    problems = []
    for cls, base in checks:
        # Python 3.13+ adds __firstlineno__/__static_attributes__ to every class; ignore dunders.
        own = {n for n in vars(cls) if not n.startswith("__")}
        clash = (own - ALLOWED) & _tk_names(base)
        if clash:
            problems.append((cls.__name__, sorted(clash)))
    assert not problems, problems


def test_no_module_uses_a_name_it_never_imports_or_defines():
    """Import Vault once called remove_rule() without importing it: a NameError only that path would hit."""
    import builtins
    problems = []
    for path in glob.glob(os.path.join(ROOT, "cmdvault", "*.py")) + [os.path.join(ROOT, "main.py")]:
        with open(path, encoding="utf-8") as f:
            tree = ast.parse(f.read())
        known = set(dir(builtins)) | {"__file__", "__name__"}
        for n in ast.walk(tree):
            if isinstance(n, (ast.Import, ast.ImportFrom)):
                known |= {(a.asname or a.name).split(".")[0] for a in n.names}
            elif isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                known.add(n.name)
            elif isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store):
                known.add(n.id)
            elif isinstance(n, ast.arg):
                known.add(n.arg)
            elif isinstance(n, ast.ExceptHandler) and n.name:
                known.add(n.name)
        problems += [f"{os.path.basename(path)}: {n.id} (line {n.lineno})" for n in ast.walk(tree)
                     if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load) and n.id not in known]
    assert not problems, problems


def test_every_picker_and_popup_names_its_parent_window():
    # Without parent= a picker or pop-up belongs to the main window and can open behind a modal dialog,
    # which then looks frozen.
    missing = []
    for path in sorted(glob.glob(os.path.join(ROOT, "cmdvault", "*.py"))):
        with open(path, encoding="utf-8") as f:
            tree = ast.parse(f.read())
        # pickers anywhere; pop-ups inside classes (the dialogs)
        in_class = {n for c in ast.walk(tree) if isinstance(c, ast.ClassDef) and path.endswith("_dialog.py")
                    for n in ast.walk(c)}
        for node in ast.walk(tree):
            if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                    and isinstance(node.func.value, ast.Name)
                    and (node.func.value.id == "filedialog" or (node.func.value.id == "messagebox" and node in in_class))
                    and not any(k.arg == "parent" for k in node.keywords)):
                missing.append(f"{os.path.basename(path)}:{node.lineno}")
    assert not missing, missing
