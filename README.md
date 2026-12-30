# gv: Git Visualizer

A small Python command-line tool that makes git easier to understand. You run a git command through `gv.py`, and it shows a **decision tree** of what git could have done, with the path that **actually happened** highlighted in green.

![gv.py demo](docs/demo.png)

Git commands are often silent or cryptic. When one fails or does nothing, beginners can't tell why. `gv.py` adds that missing explanation.

## What it does

For every supported command, the tool:

1. **Checks the repo state before** running anything (does the branch exist? are files staged?).
2. **Runs the real git command** and records whether it succeeded.
3. **Draws a decision tree** and marks the path taken with `<== TAKEN`.
4. **Prints Before / After status** so you can watch codes like `??` become `A `.
5. **Always prints the commit graph** (`git log --graph --oneline --all --decorate`).

Example: switching branches while you have an uncommitted edit that would be overwritten:

```
git switch clash
Does branch 'clash' exist?
├── No  -> Error: branch not found -> End
└── Yes -> Already on this branch?
    ├── Yes -> Nothing to do -> End
    └── No  -> Any uncommitted changes?   <== TAKEN
        ├── Yes -> Did git allow the switch?   <== TAKEN
        │   ├── No  -> Stop: commit first -> End   <== TAKEN
        │   └── Yes -> Carry changes over -> End
        └── No  -> Move HEAD to clash -> Replace files -> End
```

## Supported commands

| Command | What the tree shows |
|---|---|
| `switch <name>` | Branch exists, already on it, uncommitted changes, allowed or blocked |
| `add <file>` | Missing vs new vs modified vs unchanged file |
| `commit -m "msg"` | Staged vs unstaged vs nothing to commit |
| `status` | Staged, unstaged and untracked changes |
| `branch`, `branch <name>`, `branch -d <name>` | List, create, safe delete |
| `merge <name>` | Up to date, fast-forward, merge commit, conflict |
| `restore <file>`, `restore --staged <file>` | Discard edits vs unstage |
| `stash`, `stash pop`, `stash list` | Save work aside, bring it back, list |

Any other command or flag form (for example `add .` or `commit -am`) prints `No tree for this command yet`, runs the real git command normally, and never crashes.

## Requirements

- Windows 10/11 with PowerShell (Windows Terminal recommended)
- [Git for Windows](https://git-scm.com/download/win)
- Python 3.8 or newer
- The [`rich`](https://github.com/Textualize/rich) library

## Install

```powershell
git clone https://github.com/Rohannargundkar/git-visualizer.git
cd git-visualizer
pip install -r requirements.txt
```

## Usage

Run it from inside the git repository you want to practise on, and point to `gv.py`:

```powershell
cd C:\path\to\your-practice-repo
python C:\path\to\git-visualizer\gv.py status
python C:\path\to\git-visualizer\gv.py branch feature
python C:\path\to\git-visualizer\gv.py switch feature
```

If `python` isn't recognised, use `py` instead.

> **Tip:** keep `gv.py` outside the repo you are practising in, otherwise git sees it as an untracked file and some trees will show uncommitted changes.

## Colours

- **Bold green:** the path that actually happened (`<== TAKEN`)
- **Dim grey:** other branches of the tree
- **Normal text:** headings, git's real output, Before/After, commit graph

## Safety

`gv.py` does **not** simulate git. It runs **real** commands on your repository.

- `restore <file>` permanently discards unstaged edits.
- `branch -d <name>` deletes a local branch pointer (git refuses if it is unmerged).
- Force flags such as `branch -D` and `reset --hard` are deliberately not given a tree.

Practise in a throwaway folder first.

## How it works

Every command follows the same three-step recipe inside its own `show_<command>()` function:

1. Ask git questions **before** the command, because the state changes afterwards.
2. Run the real command through `subprocess.run`.
3. Print the tree, adding `tag(condition)` to each line so only the true path is marked.

The main section reads `sys.argv`, picks the right function, and falls back to a plain passthrough for anything unsupported.

## Project structure

```
git-visualizer/
├── gv.py              # the whole tool (single file)
├── GUIDE.txt          # beginner's guide with diagrams and examples for every command
├── requirements.txt   # rich
├── README.md
└── docs/
    └── demo.png       # screenshot of the coloured tree
```

## Learn more

See [GUIDE.txt](GUIDE.txt) for a full beginner's walkthrough: setup, status-code cheat sheet, and sample output for every command.

## Limitations

- Trees appear only for the exact command forms listed above.
- Windows and PowerShell are the tested setup.
- Only local operations are covered (no `push`, `pull` or `rebase`).

## Built with AI assistance

I built this project as a way to learn Python and git, with help from Claude (Anthropic) for writing and explaining the code. I tested the commands and paths myself in practice repositories.

## Author

**Rohan Nargundkar**, Electronics and Communication Engineering student
Portfolio: https://rohannargundkar.github.io/

## License

MIT, see `LICENSE` (add it from GitHub: *Add file → Create new file → name it `LICENSE` → choose a template*).
