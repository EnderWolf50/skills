---
name: dotfiles
description: Change the user's machines through the chezmoi dotfiles repo, then sync the machines. Use when installing or adding a CLI tool, skill, MCP server, agent plugin or Claude Code setting, renaming a skill, editing a file chezmoi manages (the ones `chezmoi managed` lists, under ~/.claude, ~/.codex, ~/.gemini or ~/.config, and ~/.gitconfig), or asked to sync ("sync Windows and WSL") after a dotfiles pull request lands.
---

The dotfiles repo is the single source of truth for every machine: Windows (PowerShell 7) and, where installed, WSL (zsh); `chezmoi source-path` prints its checkout on each. Its `README.md` maps every file and which keys each one owns; this skill holds the editing rules. A change lands on one OS and reaches the other only through this procedure.

**WSL present?** On Windows, check `wsl.exe -l -q`: it exits 0 and names a distro only when WSL is installed. Otherwise the machine is Windows only: skip every WSL step below (the bridge, the WSL side of Sync).

## Change

1. **Look it up.** Read the current source with `git -C "$(chezmoi source-path)" fetch` and `git show origin/main:<path>`. Read `README.md`, then search `.chezmoidata/tools.toml` for the tool's name and command, `skills.toml` for the skill, and `claude.toml` for the setting or server. Done: you know whether an entry already exists and which file owns the change.
2. **Choose the shape.** A tool is a CLI entry in `tools.toml` plus, when an agent drives it, a skill in `skills.toml`. An MCP server in `[claude.mcp]` carries a comment beside it naming why it is an MCP server rather than a CLI. A Claude Code setting goes under the `claude.toml` table that matches how it merges (`set`, `merge`, `append`). MCP servers, plugins (`plugins.toml`) and skills are shared by three agent hosts, Claude Code, Codex and Antigravity (`agy`): the change, and any doc it touches, says what each host gets or why one is left out (README "Agent hosts"). Done: one file and one table named for each piece, and each of the three hosts accounted for.

   **Renaming or re-laying out a skill** touches three places: its entry in `.chezmoidata/skills.toml`, its folder in the EnderWolf50/skills checkout, and the installed copy under `~/.agents/skills`. Done: all three are listed with the change each needs before any is edited; the first two change through a pull request each, the third through Sync.
3. **Edit in a worktree** of the dotfiles repo on a feature branch, starting from fresh `origin/main`. Every tool entry carries an install path for **both** OSes:
   - Windows: `winget`, `scoop`, `npm`, `psgallery` or `go`.
   - Linux: `brew`, `cask`, `npm` or `go`. `run_before_install-tools.sh` tries them in that order; a `go` value installs with `go install` into `~/.local/bin` once mise has Go, so a Go tool needs nothing more.
   - A tool only one OS uses says so: `os = "windows"`, or a `note` naming why Linux has none.
   Done: each new or changed entry installs on both OSes, or names the OS that skips it.
4. **Check** from the worktree root: `python3 .github/check.py` (lefthook runs it on commit), `uv run --no-project --script .github/check-codex.py` and `python3 .github/check-agent-plugins.py`. CI runs all three on Linux. Done: each exits 0.
5. **Open a pull request**: commit, push, `gh pr create`. The user merges it.

## Sync after landing

Run on the OS you are on, then, when WSL is present, on the other through the bridge below.

1. **Pull**: `git -C "$(chezmoi source-path)" pull --ff-only`. Done: source at `origin/main`.
2. **Drift**: `chezmoi status`. For each target not marked `R`, `chezmoi diff <target>`, then `chezmoi apply --force <target>`. Done: `chezmoi status` lists only `R` lines.
3. **Apply**: `chezmoi apply --no-tty </dev/null` (start it in the background: the first install-tools run can take minutes). Done: exit 0.
4. **Verify** each tool you added or changed: `<tool> --version` (or the entry's `check` command) on each OS synced. A new skill shows up in `ls ~/.agents/skills`. Done: every one answers on each OS synced; a missing one is reported with the OS and the install line that failed.

### Cross-OS bridge

Only when WSL is present.

From WSL into Windows:

```bash
timeout 500 "/mnt/c/Program Files/PowerShell/7/pwsh.exe" -NoProfile -c 'git -C "$(chezmoi source-path)" pull --ff-only; chezmoi status'
timeout 500 "/mnt/c/Program Files/PowerShell/7/pwsh.exe" -NoProfile -c 'chezmoi apply --no-tty'
```

From Windows (Git Bash) into WSL:

```bash
MSYS_NO_PATHCONV=1 wsl.exe -e bash -lc 'chezmoi update --no-tty </dev/null'
```

`bash -lc` loads the login PATH, where chezmoi lives (`~/.local/bin`; older installs had `~/bin`). When `chezmoi` is not found, run `wsl.exe -e bash -lc 'command -v chezmoi'` and use the absolute path it prints. `chezmoi update` pulls and applies in one; run `chezmoi status` through the same bridge first when drift is possible.
