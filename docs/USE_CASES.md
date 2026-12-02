# Command Vault use cases

Practical examples, written for beginners. In each one you click **+ Add**, fill in the fields shown, save, select the entry and click **Run**.

> **Read this first.** Command Vault runs the command you give it, with your own permissions, exactly as if you typed it in a terminal. Commands such as `rm`, `git clean`, `git reset --hard`, `del` or anything with `sudo` can delete or overwrite files permanently. Test a new entry in an empty or throw-away folder first, and never paste a command you don't understand.

Entries marked **safe** below only read information or start a program. Entries marked **changes files** modify your project or computer.

## 1. Git shortcuts for a project

| Field | Value |
|---|---|
| Name | `Project status` |
| Command | `git status` |
| Working Directory | the folder of your project |
| Run mode | Open in Terminal |

**Safe.** Shows what changed. Make similar entries for `git pull`, `git log --oneline -10` and `git diff`.

### A commit that asks for the message (changes files)

| Field | Value |
|---|---|
| Name | `Commit` |
| Command | `git add -A && git commit -m "{{message:update|Commit message}}"` |
| Working Directory | your project |

`{{message:update|Commit message}}` is an input box. Each time you run the entry, Command Vault asks "Commit message" (pre-filled with `update`) and shows the final command before it runs. `git add -A` stages every change in the folder, so check `git status` first.

### Push (changes the remote repository)

| Field | Value |
|---|---|
| Name | `Push` |
| Command | `git push` |
| Working Directory | your project |

Pushing publishes your commits. Don't add `--force` to a saved entry unless you are sure.

## 2. Start a local development server (safe)

| Field | Value |
|---|---|
| Name | `Dev server` |
| Command | `npm run dev` |
| Working Directory | your web project |
| Run mode | Run Silently, or Open in Terminal |

In **Open in Terminal** mode you see the server's output in its own window. In **Run Silently** mode it runs in the background: the list shows `● running` and the console panel shows its output. Click **Stop** to end it. For a plain static site try `python3 -m http.server 8000`.

## 3. The same command in several projects

Make one entry per project, each with its own Working Directory but the same command, for example `Build: site-a` and `Build: site-b`, both running `npm run build`. Put them in a category such as `Builds`, then use the category list on the left and **Run All** to run every visible entry (it asks before it does).

## 4. Repeating maintenance tasks

Write the task as a small script file, test it by hand, then add the script in Command Vault:

| Field | Value |
|---|---|
| Name | `Weekly cleanup` |
| Command | the path to your script, e.g. `/home/you/scripts/cleanup.sh` |
| Run mode | Run Silently |
| Schedule | Run on a schedule, e.g. at `09:00` on Mondays |

The schedule is registered with cron (Linux/macOS) or Task Scheduler (Windows), so it runs even when Command Vault is closed. If a scheduled run fails, a red warning appears next to the entry, and **Last run** shows its exit code and output.

**Changes files.** A cleanup script usually deletes things. Make it print what it would delete before you let it delete, and point it at a specific folder, never a bare `/` or your home folder.

You can also repeat a job every N minutes or hours, optionally only between two times (for example every 30 minutes from 08:00 to 18:00). The smallest step is one minute.

## 5. Organize commands into categories

Click **+ New Category** (bottom left) and add categories such as `Git`, `Servers`, `Maintenance`. Choose a category when you create an entry, and use the search box to find an entry by name.

## 6. Background programs

Choose **Run Silently** for something that should have no window, such as a sync tool or a local server. Output appears in the console panel. While it runs the entry shows `● running`; select it and click **Stop** to end it. This works for Silent mode only; a terminal window is closed by hand.

## 7. Start things when you log in

In an entry's **Startup** section, tick the run-at-startup option. In Settings you can also make Command Vault itself start at login.

## Placeholders cheat sheet

| You write | You get |
|---|---|
| `{{name}}` | a box named `name`, empty |
| `{{name:default}}` | a box pre-filled with `default` |
| `{{name:default\|Question}}` | the same, showing "Question" as the prompt |

Values are put into the command as typed, so don't paste text you don't trust into an input box.
