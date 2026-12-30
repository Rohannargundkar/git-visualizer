import os
import subprocess
import sys

from rich.console import Console

# Assumption: No updated gv.py (with add, commit, and rich colours) was attached
# in this workspace, so this complete file preserves Step 1's show_switch and
# includes show_add, show_commit, and the rich coloured print() to match the spec.

# Make sure tree characters (├ └ │) display properly on Windows terminals.
sys.stdout.reconfigure(encoding="utf-8")

# Create a single rich Console object used by our custom print() function.
console = Console()


def print(*args, sep=" ", end="\n"):
    """Override built-in print() to colour decision trees with rich."""
    # Join all passed items into one plain string, just like Python's normal print().
    text = sep.join(str(item) for item in args)
    # markup=False prevents git text like "[main 4809079]" from being parsed as colour tags.
    # highlight=False stops rich from auto-colouring numbers, paths, or quotes.
    if "<== TAKEN" in text:
        console.print(text, style="bold green", end=end, markup=False, highlight=False)
    elif any(char in text for char in ("├", "└", "│")):
        console.print(text, style="dim", end=end, markup=False, highlight=False)
    else:
        console.print(text, end=end, markup=False, highlight=False)


def git(args):
    """Run a git command and return (exit_code, combined_output)."""
    # ["git"] + args builds a command list like ["git", "switch", "main"].
    # capture_output=True saves what git prints instead of showing it right away.
    # text=True gives us normal Python strings instead of raw bytes.
    result = subprocess.run(["git"] + args, capture_output=True, text=True)
    # Exit code 0 means success; any other number means git hit an error.
    return result.returncode, result.stdout + result.stderr


def tag(taken):
    """Return the marker string if this path was taken, otherwise nothing."""
    if taken:
        return "   <== TAKEN"
    return ""


def short_status():
    """Return git's short status text, or a friendly message if clean."""
    # --short prints one compact line per changed/new file (e.g. "M  file.txt").
    _, output = git(["status", "--short"])
    # Use .strip() only to check if there is no output at all.
    # Return .rstrip() so git's leading space stays intact (e.g. " M file.txt" means unstaged).
    if output.strip() == "":
        return "(clean, nothing changed)"
    return output.rstrip()


def show_switch(name):
    """Show a decision tree for 'git switch <name>'."""
    # --- Step A: Ask git questions BEFORE running the real command ---

    # Check if a local branch with this name exists.
    # Local branches live under "refs/heads/<name>" inside git.
    # --verify checks the exact name; --quiet hides output so we only read the exit code.
    code, _ = git(["show-ref", "--verify", "--quiet", f"refs/heads/{name}"])
    exists = code == 0

    # Find out which branch we are currently on.
    # Returns an empty string if HEAD is detached (not on any branch).
    _, current_output = git(["branch", "--show-current"])
    current_branch = current_output.strip()
    already_on = current_branch == name

    # Save the working-tree status before switching so we can compare before/after.
    before = short_status()
    has_changes = before != "(clean, nothing changed)"

    # --- Step B: Run the real git command ---
    switch_code, switch_output = git(["switch", name])
    ok = switch_code == 0

    # Check the status again after the command ran.
    after = short_status()

    # --- Step C: Decide which path in the tree was actually taken ---
    # Each variable combines previous checks so only one branch lights up at each fork.
    branch_missing = not exists
    branch_exists = exists
    already_here = branch_exists and already_on
    need_switch = branch_exists and not already_on
    has_edits = need_switch and has_changes
    no_edits = need_switch and not has_changes
    blocked = has_edits and not ok
    carried = has_edits and ok

    # Print the decision tree with "<== TAKEN" on the path that happened.
    print(f"git switch {name}")
    print(f"Does branch '{name}' exist?")
    print(f"├── No  -> Error: branch not found -> End{tag(branch_missing)}")
    print(f"└── Yes -> Already on this branch?{tag(branch_exists)}")
    print(f"    ├── Yes -> Nothing to do -> End{tag(already_here)}")
    print(f"    └── No  -> Any uncommitted changes?{tag(need_switch)}")
    print(f"        ├── Yes -> Did git allow the switch?{tag(has_edits)}")
    print(f"        │   ├── No  -> Stop: commit first -> End{tag(blocked)}")
    print(f"        │   └── Yes -> Carry changes over -> End{tag(carried)}")
    print(f"        └── No  -> Move HEAD to {name} -> Replace files -> End{tag(no_edits)}")

    # Print git's real message so nothing is hidden from you.
    print()
    print("Git output:")
    print(switch_output.strip() or "(no output)")

    # Show the folder status before and after the switch.
    print()
    print(f"Before: {before}")
    print(f"After:  {after}")


def show_add(path):
    """Show a decision tree for 'git add <file>' (single file only)."""
    # Assumption: <path> is a single file path (not "." or a wildcard).
    # --- Step A: Ask git questions BEFORE running the real command ---

    # Check if the file exists right now on disk.
    exists_on_disk = os.path.exists(path)

    # Check if git is already tracking this file (even if you deleted it from disk).
    # --error-unmatch returns 0 when tracked, non-zero when untracked or missing.
    tracked_code, _ = git(["ls-files", "--error-unmatch", "--", path])
    is_tracked = tracked_code == 0

    # Ask for this one file's porcelain status (always 2 status characters + space + path).
    _, file_status = git(["status", "--porcelain", "--", path])
    lines = file_status.splitlines()
    first_line = lines[0] if lines else ""

    # "??" means a brand-new file git has never tracked before.
    is_untracked = first_line.startswith("??")
    # Column 2 (index 1) is the unstaged column: anything other than a space means unstaged work.
    has_unstaged = len(first_line) >= 2 and not is_untracked and first_line[1] != " "

    before = short_status()

    # --- Step B: Run the real git command ---
    add_code, add_output = git(["add", path])
    ok = add_code == 0

    after = short_status()

    # --- Step C: Decide which path in the tree was actually taken ---
    file_missing = not exists_on_disk and not is_tracked
    file_found = not file_missing
    new_file = file_found and is_untracked and ok
    not_new = file_found and not is_untracked
    staged_edit = not_new and has_unstaged and ok
    nothing_new = not_new and not has_unstaged and ok

    print(f"git add {path}")
    print(f"Does '{path}' exist or is it tracked?")
    print(f"├── No  -> Error: file not found -> End{tag(file_missing)}")
    print(f"└── Yes -> Is it a new (untracked) file?{tag(file_found)}")
    print(f"    ├── Yes -> New (untracked) -> Copy into staging area -> End{tag(new_file)}")
    print(f"    └── No  -> Does it have unstaged changes?{tag(not_new)}")
    print(f"        ├── Yes -> Stage the updated file -> End{tag(staged_edit)}")
    print(f"        └── No  -> Nothing new to stage (already clean or staged) -> End{tag(nothing_new)}")

    if file_found and not ok:
        print()
        print("Note: git refused to add this file (it may be ignored by .gitignore).")

    print()
    print("Git output:")
    print(add_output.strip() or "(no output)")

    print()
    print(f"Before: {before}")
    print(f"After:  {after}")


def show_commit(message):
    """Show a decision tree for 'git commit -m \"<message>\"'."""
    # --- Step A: Ask git questions BEFORE running the real command ---

    # Use --porcelain for stable, machine-friendly two-column output.
    # Column 1 (line[0]) = staged changes, column 2 (line[1]) = unstaged changes, "??" = untracked.
    _, status_out = git(["status", "--porcelain"])
    lines = status_out.splitlines()

    has_staged = any(len(line) >= 2 and line[0] not in (" ", "?") for line in lines)
    has_unstaged = any(len(line) >= 2 and not line.startswith("??") and line[1] != " " for line in lines)
    has_untracked = any(line.startswith("??") for line in lines)

    before = short_status()

    # --- Step B: Run the real git command ---
    commit_code, commit_output = git(["commit", "-m", message])
    ok = commit_code == 0

    after = short_status()

    # --- Step C: Decide which path in the tree was actually taken ---
    committed = has_staged and ok
    commit_failed = has_staged and not ok
    not_staged = not has_staged
    need_add = not_staged and (has_unstaged or has_untracked)
    nothing_changed = not_staged and not need_add

    print(f'git commit -m "{message}"')
    print("Are there any staged changes?")
    print(f"├── Yes -> Did git create the commit?{tag(has_staged)}")
    print(f"│   ├── Yes -> Snapshot saved -> Move branch pointer -> End{tag(committed)}")
    print(f"│   └── No  -> Commit failed (check git output below) -> End{tag(commit_failed)}")
    print(f"└── No  -> Are there unstaged or untracked changes?{tag(not_staged)}")
    print(f"    ├── Yes -> Nothing committed: run add first -> End{tag(need_add)}")
    print(f"    └── No  -> Nothing to commit (working folder is clean) -> End{tag(nothing_changed)}")

    print()
    print("Git output:")
    print(commit_output.strip() or "(no output)")

    print()
    print(f"Before: {before}")
    print(f"After:  {after}")


def show_status():
    """Show a decision tree explaining staged, unstaged, and untracked files."""
    # --- Step A: Ask git questions BEFORE running the real command ---
    _, branch_out = git(["branch", "--show-current"])
    current_branch = branch_out.strip() or "(detached HEAD)"

    # Read porcelain status so column positions are always predictable.
    _, porcelain = git(["status", "--porcelain"])
    lines = porcelain.splitlines()

    # Each line can count toward BOTH staged and unstaged (for example, "MM file.txt").
    has_staged = any(len(line) >= 2 and line[0] not in (" ", "?") for line in lines)
    has_unstaged = any(len(line) >= 2 and not line.startswith("??") and line[1] != " " for line in lines)
    has_untracked = any(line.startswith("??") for line in lines)

    has_any = has_staged or has_unstaged or has_untracked
    is_clean = not has_any

    # --- Step B: Run the real git command (read-only, changes no files) ---
    _, status_output = git(["status"])

    # --- Step C: Print the decision tree ---
    print(f"git status   (current branch: {current_branch})")
    print("Is anything changed?")
    print(f"├── No  -> Clean, nothing to commit -> End{tag(is_clean)}")
    print(f"└── Yes -> Which kinds of changes exist?{tag(has_any)}")
    # These three lines are independent: more than one can be marked TAKEN at the same time.
    print(f"    ├── Staged changes (ready to commit){tag(has_staged)}")
    print(f"    ├── Unstaged changes (edited, not added){tag(has_unstaged)}")
    print(f"    └── Untracked files (new, git not watching){tag(has_untracked)}")

    print()
    print("Git output:")
    print(status_output.strip() or "(no output)")


def show_branch(branch_args):
    """Handle 'branch' (list), 'branch <name>' (create), and 'branch -d <name>' (delete)."""
    # Plain "git branch": just list all local branches with the current one marked by *.
    if len(branch_args) == 0:
        print("git branch")
        _, output = git(["branch"])
        print(output.rstrip() or "(no branches yet - make your first commit)")
        return

    # "git branch <name>": create a new branch at the current commit without switching to it.
    if len(branch_args) == 1:
        name = branch_args[0]
        # --- Step A: Check if the branch already exists ---
        code, _ = git(["show-ref", "--verify", "--quiet", f"refs/heads/{name}"])
        exists = code == 0

        # --- Step B: Run the real git command ---
        create_code, create_output = git(["branch", name])
        ok = create_code == 0

        # --- Step C: Print the decision tree ---
        already_exists = exists
        created = (not exists) and ok

        print(f"git branch {name}")
        print(f"Does branch '{name}' already exist?")
        print(f"├── Yes -> Error: branch already exists -> End{tag(already_exists)}")
        print(f"└── No  -> Create '{name}' at current commit (does NOT switch HEAD) -> End{tag(created)}")

        if (not exists) and (not ok):
            print()
            print("Note: Could not create branch (a brand-new repo needs at least one commit first).")

        print()
        print("Git output:")
        print(create_output.strip() or f"(created branch '{name}')")
        return

    # "git branch -d <name>": safe delete (git refuses if the branch is not merged).
    if len(branch_args) == 2 and branch_args[0] == "-d":
        name = branch_args[1]
        # --- Step A: Ask git questions BEFORE deleting ---
        code, _ = git(["show-ref", "--verify", "--quiet", f"refs/heads/{name}"])
        exists = code == 0

        _, current_out = git(["branch", "--show-current"])
        is_current = current_out.strip() == name

        # Assumption: for local beginner repos, "merged" means ancestor of HEAD.
        is_merged = False
        if exists and not is_current:
            merge_code, _ = git(["merge-base", "--is-ancestor", name, "HEAD"])
            is_merged = merge_code == 0

        # --- Step B: Run the real git command ---
        # DESTRUCTIVE: this permanently removes the local branch pointer if git allows it.
        del_code, del_output = git(["branch", "-d", name])
        ok = del_code == 0

        # --- Step C: Print the decision tree ---
        branch_missing = not exists
        branch_exists = exists
        cannot_delete_current = branch_exists and is_current
        not_current = branch_exists and not is_current
        deleted = not_current and is_merged and ok
        refused_unmerged = not_current and (not is_merged or not ok)

        print(f"git branch -d {name}")
        print(f"Does branch '{name}' exist?")
        print(f"├── No  -> Error: branch not found -> End{tag(branch_missing)}")
        print(f"└── Yes -> Is it the current branch?{tag(branch_exists)}")
        print(f"    ├── Yes -> Refused: cannot delete the branch you are on -> End{tag(cannot_delete_current)}")
        print(f"    └── No  -> Is it merged into HEAD?{tag(not_current)}")
        print(f"        ├── Yes -> Branch deleted -> End{tag(deleted)}")
        print(f"        └── No  -> Refused: unmerged commits ('git branch -D' would force it) -> End{tag(refused_unmerged)}")

        print()
        print("Git output:")
        print(del_output.strip() or "(no output)")


def show_merge(name):
    """Show a decision tree for 'git merge <name>'."""
    # --- Step A: Ask git questions BEFORE running the real command ---
    code, _ = git(["show-ref", "--verify", "--quiet", f"refs/heads/{name}"])
    exists = code == 0

    _, current_out = git(["branch", "--show-current"])
    current_branch = current_out.strip()
    already_on = current_branch == name

    before = short_status()
    has_changes = before != "(clean, nothing changed)"

    # Classify branch history BEFORE merging (because after merging, HEAD will have moved!).
    target_in_head = False
    head_in_target = False
    if exists and not already_on:
        # Exit code 0 means <name>'s tip commit is already reachable from HEAD.
        a_code, _ = git(["merge-base", "--is-ancestor", name, "HEAD"])
        target_in_head = a_code == 0
        # Exit code 0 means HEAD's tip commit is reachable from <name> (linear history ahead).
        b_code, _ = git(["merge-base", "--is-ancestor", "HEAD", name])
        head_in_target = b_code == 0

    # --- Step B: Run the real git command ---
    # --no-edit keeps git's default merge commit message so no editor window pops up.
    merge_code, merge_output = git(["merge", "--no-edit", name])
    ok = merge_code == 0

    after = short_status()

    # --- Step C: Decide which path in the tree was actually taken ---
    branch_missing = not exists
    branch_exists = exists
    same_branch = branch_exists and already_on
    need_merge = branch_exists and not already_on

    has_conflict = need_merge and (merge_code != 0) and ("CONFLICT" in merge_output)
    # If git failed without a merge conflict while edits were present, dirty files blocked it.
    blocked_by_dirty = need_merge and has_changes and (not ok) and (not has_conflict)

    check_history = need_merge and not blocked_by_dirty
    # Check target_in_head BEFORE head_in_target: if both point to the same commit,
    # both ancestor checks return 0, and the right label is "Already up to date".
    up_to_date = check_history and target_in_head
    fast_forward = check_history and (not target_in_head) and head_in_target
    diverged = check_history and (not target_in_head) and (not head_in_target)
    merged_cleanly = diverged and ok
    merged_conflict = diverged and has_conflict

    print(f"git merge {name}")
    print(f"Does branch '{name}' exist?")
    print(f"├── No  -> Error: branch not found -> End{tag(branch_missing)}")
    print(f"└── Yes -> Already on '{name}'?{tag(branch_exists)}")
    print(f"    ├── Yes -> Nothing to merge (same branch) -> End{tag(same_branch)}")
    print(f"    └── No  -> Any uncommitted changes?{tag(need_merge)}")
    print(f"        ├── Yes -> Blocked by uncommitted changes? (commit or stash first){tag(blocked_by_dirty)}")
    print(f"        └── Check history (git merge-base --is-ancestor){tag(check_history)}")
    print(f"            ├── Target is ancestor of HEAD -> Already up to date -> End{tag(up_to_date)}")
    print(f"            ├── HEAD is ancestor of target -> Fast-forward: just move the pointer -> End{tag(fast_forward)}")
    print(f"            └── Neither -> Diverged: real merge -> Conflict?{tag(diverged)}")
    print(f"                ├── No  -> Merge commit created -> End{tag(merged_cleanly)}")
    print(f"                └── Yes -> Stopped: fix files, then add + commit, or run 'git merge --abort' -> End{tag(merged_conflict)}")

    if need_merge and has_changes and not blocked_by_dirty:
        print()
        print("Note: You had uncommitted changes, but git was still able to run the merge.")

    print()
    print("Git output:")
    print(merge_output.strip() or "(no output)")

    print()
    print(f"Before: {before}")
    print(f"After:  {after}")


def show_restore(path, staged=False):
    """Show a decision tree for 'restore <file>' or 'restore --staged <file>'."""
    # --- Step A: Ask git questions BEFORE running the real command ---
    tracked_code, _ = git(["ls-files", "--error-unmatch", "--", path])
    is_tracked = tracked_code == 0

    _, file_status = git(["status", "--porcelain", "--", path])
    lines = file_status.splitlines()
    first_line = lines[0] if lines else ""

    is_untracked = first_line.startswith("??")
    # Column 1 (index 0) tracks staged changes; column 2 (index 1) tracks unstaged edits.
    is_staged = len(first_line) >= 2 and first_line[0] not in (" ", "?")
    has_unstaged = len(first_line) >= 2 and not is_untracked and first_line[1] != " "

    before = short_status()

    if staged:
        # --- Step B: Unstage the file (keeps your edits in the folder) ---
        restore_code, restore_output = git(["restore", "--staged", path])
        ok = restore_code == 0
        after = short_status()

        # --- Step C: Print the decision tree ---
        unstaged_ok = is_staged and ok
        nothing_to_unstage = not is_staged

        print(f"git restore --staged {path}")
        print(f"Is '{path}' staged?")
        print(f"├── Yes -> Moved back to unstaged (edits kept) -> End{tag(unstaged_ok)}")
        print(f"└── No  -> Nothing to unstage -> End{tag(nothing_to_unstage)}")

        if is_staged and not ok:
            print()
            print("Note: git could not unstage this file (a repo with zero commits has no HEAD yet).")
    else:
        # --- Step B: Discard unstaged edits in the working folder ---
        # DESTRUCTIVE: this permanently discards unstaged edits to <path> and cannot be undone.
        restore_code, restore_output = git(["restore", path])
        ok = restore_code == 0
        after = short_status()

        # --- Step C: Print the decision tree ---
        not_tracked = not is_tracked
        discarded = is_tracked and has_unstaged and ok
        nothing_to_restore = is_tracked and not has_unstaged

        print(f"git restore {path}")
        print(f"Is '{path}' tracked by git?")
        print(f"├── No  -> Error: untracked or not found (nothing to restore) -> End{tag(not_tracked)}")
        print(f"└── Yes -> Does it have unstaged edits?{tag(is_tracked)}")
        print(f"    ├── Yes -> Edits DISCARDED (cannot be undone!) -> End{tag(discarded)}")
        print(f"    └── No  -> Nothing to restore -> End{tag(nothing_to_restore)}")

        if discarded:
            print()
            print(f"WARNING: Unstaged edits in '{path}' were permanently DISCARDED. This cannot be undone.")

    print()
    print("Git output:")
    print(restore_output.strip() or "(no output)")

    print()
    print(f"Before: {before}")
    print(f"After:  {after}")


def show_stash(action):
    """Handle 'stash', 'stash pop', and 'stash list'."""
    if action == "list":
        print("git stash list")
        _, list_output = git(["stash", "list"])
        print(list_output.strip() or "(no stashes saved)")
        return

    if action == "save":
        # --- Step A: Ask git questions BEFORE stashing ---
        _, porcelain = git(["status", "--porcelain"])
        lines = porcelain.splitlines()
        # Any line that does not start with "??" is a tracked file (staged or unstaged).
        has_tracked_changes = any(not line.startswith("??") for line in lines)

        before = short_status()

        # --- Step B: Run the real git command ---
        stash_code, stash_output = git(["stash"])
        ok = stash_code == 0
        after = short_status()

        # --- Step C: Print the decision tree ---
        saved = has_tracked_changes and ok
        nothing_to_save = not has_tracked_changes

        print("git stash")
        print("Any tracked changes (staged or unstaged)?")
        print(f"├── Yes -> Saved aside -> Tracked folder back to clean -> End{tag(saved)}")
        print(f"└── No  -> No local changes to save -> End{tag(nothing_to_save)}")

        if has_tracked_changes and not ok:
            print()
            print("Note: git could not stash these changes (see Git output below).")

        print()
        print("Note: Untracked files are NOT stashed by default (they stay in your folder).")

        print()
        print("Git output:")
        print(stash_output.strip() or "(no output)")

        print()
        print(f"Before: {before}")
        print(f"After:  {after}")
        return

    if action == "pop":
        # --- Step A: Check whether any stash entry exists ---
        _, stash_list_out = git(["stash", "list"])
        has_stash = stash_list_out.strip() != ""

        before = short_status()

        # --- Step B: Run the real git command ---
        pop_code, pop_output = git(["stash", "pop"])
        ok = pop_code == 0
        after = short_status()

        # --- Step C: Print the decision tree ---
        no_stash = not has_stash
        has_conflict = has_stash and (("CONFLICT" in pop_output) or (not ok))
        restored_clean = has_stash and ok

        print("git stash pop")
        print("Is there a stash?")
        print(f"├── No  -> Error: no stash entries found -> End{tag(no_stash)}")
        print(f"└── Yes -> Restore top stash -> Conflict (or blocked)?{tag(has_stash)}")
        print(f"    ├── No  -> Changes restored and stash dropped -> End{tag(restored_clean)}")
        print(f"    └── Yes -> Conflict/error: stash is kept (fix files manually) -> End{tag(has_conflict)}")

        print()
        print("Git output:")
        print(pop_output.strip() or "(no output)")

        print()
        print(f"Before: {before}")
        print(f"After:  {after}")


def run_passthrough(args):
    """Run any unsupported git command normally without drawing a tree."""
    print("No tree for this command yet")
    _, output = git(args)
    if output.strip():
        print(output.strip())


# --- Main section: read sys.argv[1:] and dispatch to the right show_<command> function ---
# sys.argv[0] is "gv.py", so sys.argv[1:] holds the git command and its arguments.
args = sys.argv[1:]

if len(args) == 0:
    print("Usage: python gv.py <git command>")
    print("Trees: switch, add <file>, commit -m \"msg\", status, branch, merge, restore, stash")
    sys.exit(1)

cmd = args[0]

if cmd == "switch":
    if len(args) == 1:
        print("Usage: python gv.py switch <branch>")
        sys.exit(1)
    elif len(args) == 2:
        show_switch(args[1])
    else:
        run_passthrough(args)

elif cmd == "add":
    if len(args) == 1:
        print("Usage: python gv.py add <file>")
        sys.exit(1)
    elif len(args) == 2 and args[1] != ".":
        show_add(args[1])
    else:
        run_passthrough(args)

elif cmd == "commit":
    if len(args) == 2 and args[1] == "-m":
        print('Usage: python gv.py commit -m "<message>"')
        sys.exit(1)
    elif len(args) == 3 and args[1] == "-m":
        show_commit(args[2])
    else:
        run_passthrough(args)

elif cmd == "status" and len(args) == 1:
    show_status()

elif cmd == "branch":
    if len(args) == 1:
        show_branch([])
    elif len(args) == 2 and args[1] == "-d":
        print("Usage: python gv.py branch -d <branch>")
        sys.exit(1)
    elif len(args) == 2 and not args[1].startswith("-"):
        show_branch([args[1]])
    elif len(args) == 3 and args[1] == "-d":
        show_branch(args[1:])
    else:
        run_passthrough(args)

elif cmd == "merge":
    if len(args) == 1:
        print("Usage: python gv.py merge <branch>")
        sys.exit(1)
    elif len(args) == 2 and not args[1].startswith("-"):
        show_merge(args[1])
    else:
        run_passthrough(args)

elif cmd == "restore":
    if len(args) == 1:
        print("Usage: python gv.py restore <file>  OR  python gv.py restore --staged <file>")
        sys.exit(1)
    elif len(args) == 2 and args[1] == "--staged":
        print("Usage: python gv.py restore --staged <file>")
        sys.exit(1)
    elif len(args) == 2 and not args[1].startswith("-"):
        show_restore(args[1], staged=False)
    elif len(args) == 3 and args[1] == "--staged":
        show_restore(args[2], staged=True)
    else:
        run_passthrough(args)

elif cmd == "stash":
    if len(args) == 1:
        show_stash("save")
    elif len(args) == 2 and args[1] in ("pop", "list"):
        show_stash(args[1])
    else:
        run_passthrough(args)

else:
    run_passthrough(args)

# Always print the commit graph at the end so you can see branches and HEAD.
print()
print("Commit graph:")
_, graph = git(["log", "--graph", "--oneline", "--all", "--decorate"])
print(graph.strip() or "(no commits yet)")