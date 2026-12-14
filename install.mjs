#!/usr/bin/env node
// AGY-DeepSolve Cross-Platform Skill & CLI Installer (Linux, macOS, Windows — Zero Dependencies)
// Links (or copies) skills/deep-solve into detected coding-tool skill directories and installs
// the `deep-solve` CLI launcher into ~/.local/bin (or %USERPROFILE%\.local\bin on Windows).

import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const SKILL_SRC = path.join(__dirname, 'skills', 'deep-solve');
const SKILL_NAME = 'deep-solve';
const HOME = os.homedir();
const IS_WIN = process.platform === 'win32';
const LOCAL_BIN = path.join(HOME, '.local', 'bin');

function printHelp() {
  console.log(`AGY-DeepSolve Cross-Platform Installer (Linux, macOS, Windows)

Usage:
  node install.mjs --all [--copy]            Install skill into all detected global dirs + CLI launcher
  node install.mjs --antigravity             Install to ~/.gemini/config/skills/deep-solve + CLI launcher
  node install.mjs --agents                  Install to ~/.agents/skills/deep-solve (Open Standard)
  node install.mjs --claude                  Install to ~/.claude/skills/deep-solve
  node install.mjs --codex                   Install to ~/.codex/skills/deep-solve
  node install.mjs --cursor                  Install to ~/.cursor/skills/deep-solve
  node install.mjs --opencode                Install to OpenCode skills directory
  node install.mjs --windsurf                Install to ~/.codeium/windsurf/skills/deep-solve
  node install.mjs --project <dir> [--copy]  Install into <dir>/.agents/skills/deep-solve (no global CLI)
  node install.mjs --uninstall --all         Remove installed global links/copies and CLI launcher

Options:
  --copy       Copy files instead of symlinking/junctioning
  --no-cli     Skip installing the \`deep-solve\` launcher into ~/.local/bin
  --uninstall  Remove deep-solve from selected target(s)
  --dry-run    Show planned actions without modifying files
  -h, --help   Show this help message`);
}

function getTargetPaths() {
  const openCodeBase =
    IS_WIN && process.env.APPDATA && fs.existsSync(path.join(process.env.APPDATA, 'opencode'))
      ? path.join(process.env.APPDATA, 'opencode')
      : path.join(HOME, '.config', 'opencode');

  return {
    antigravity: { probe: path.join(HOME, '.gemini'), skillsDir: path.join(HOME, '.gemini', 'config', 'skills') },
    agents: { probe: HOME, skillsDir: path.join(HOME, '.agents', 'skills') },
    claude: { probe: path.join(HOME, '.claude'), skillsDir: path.join(HOME, '.claude', 'skills') },
    codex: { probe: path.join(HOME, '.codex'), skillsDir: path.join(HOME, '.codex', 'skills') },
    cursor: { probe: path.join(HOME, '.cursor'), skillsDir: path.join(HOME, '.cursor', 'skills') },
    opencode: { probe: openCodeBase, skillsDir: path.join(openCodeBase, 'skills') },
    windsurf: { probe: path.join(HOME, '.codeium', 'windsurf'), skillsDir: path.join(HOME, '.codeium', 'windsurf', 'skills') },
  };
}

function removeExisting(dest) {
  try {
    const st = fs.lstatSync(dest);
    if (st.isSymbolicLink()) fs.unlinkSync(dest);
    else fs.rmSync(dest, { recursive: true, force: true });
    return true;
  } catch {
    return false;
  }
}

function linkOrCopyItem(src, dest, { mode, dryRun }) {
  const isDir = fs.statSync(src).isDirectory();
  if (dryRun) {
    console.log(`  [dry-run]   ${mode === 'copy' ? 'copy' : isDir && IS_WIN ? 'junction' : 'symlink'} ${dest} -> ${src}`);
    return;
  }
  fs.mkdirSync(path.dirname(dest), { recursive: true });
  removeExisting(dest);
  if (mode === 'copy') {
    fs.cpSync(src, dest, { recursive: true });
    console.log(`  [copied]    ${dest}`);
    return;
  }
  try {
    fs.symlinkSync(src, dest, isDir ? (IS_WIN ? 'junction' : 'dir') : 'file');
    console.log(`  [${isDir && IS_WIN ? 'junction' : 'symlinked'}] ${dest} -> ${src}`);
  } catch (err) {
    fs.cpSync(src, dest, { recursive: true });
    console.log(`  [copied]    ${dest} (fallback: ${err.code || err.message})`);
  }
}

function chmodShellScripts(dir, dryRun) {
  if (IS_WIN || dryRun) return;
  const scriptsDir = path.join(dir, 'scripts');
  if (!fs.existsSync(scriptsDir)) return;
  for (const f of fs.readdirSync(scriptsDir)) {
    if (!f.endsWith('.sh')) continue;
    try {
      fs.chmodSync(path.join(scriptsDir, f), 0o755);
    } catch {}
  }
}

function installCli({ mode, dryRun }) {
  if (IS_WIN) {
    const psSrc = path.join(SKILL_SRC, 'scripts', 'run_deep_solve.ps1');
    const cmdSrc = path.join(SKILL_SRC, 'scripts', 'deep-solve.cmd');
    if (fs.existsSync(psSrc)) linkOrCopyItem(psSrc, path.join(LOCAL_BIN, 'deep-solve.ps1'), { mode, dryRun });
    if (fs.existsSync(cmdSrc)) linkOrCopyItem(cmdSrc, path.join(LOCAL_BIN, 'deep-solve.cmd'), { mode, dryRun });
    const pathEntries = (process.env.PATH || '').split(';').map((p) => p.trim().toLowerCase());
    if (!pathEntries.includes(LOCAL_BIN.toLowerCase())) {
      console.log(`  [hint]      Add "${LOCAL_BIN}" to your Windows user PATH to run \`deep-solve\` anywhere.`);
    }
  } else {
    const shSrc = path.join(SKILL_SRC, 'scripts', 'run_deep_solve.sh');
    if (fs.existsSync(shSrc)) {
      chmodShellScripts(SKILL_SRC, dryRun);
      linkOrCopyItem(shSrc, path.join(LOCAL_BIN, 'deep-solve'), { mode, dryRun });
      if (mode === 'copy' && !dryRun) {
        try {
          fs.chmodSync(path.join(LOCAL_BIN, 'deep-solve'), 0o755);
        } catch {}
      }
    }
  }
}

function uninstallCli({ dryRun }) {
  const names = IS_WIN ? ['deep-solve.ps1', 'deep-solve.cmd'] : ['deep-solve'];
  for (const name of names) {
    const dest = path.join(LOCAL_BIN, name);
    if (dryRun) {
      console.log(`  [dry-run]   remove ${dest}`);
    } else if (removeExisting(dest)) {
      console.log(`  [removed]   ${dest}`);
    } else {
      console.log(`  [skipped]   ${dest} (not installed)`);
    }
  }
}

function main() {
  if (!fs.existsSync(path.join(SKILL_SRC, 'SKILL.md'))) {
    console.error(`Error: Could not find ${path.join(SKILL_SRC, 'SKILL.md')}`);
    process.exit(1);
  }
  const argv = process.argv.slice(2);
  if (!argv.length || argv.includes('-h') || argv.includes('--help')) return printHelp();

  const paths = getTargetPaths();
  let mode = 'link';
  let action = 'install';
  let dryRun = false;
  let allMode = false;
  let noCli = false;
  let projectOnly = true;
  const targets = [];

  for (let i = 0; i < argv.length; i++) {
    const a = argv[i];
    if (a === '--all') {
      allMode = true;
      projectOnly = false;
    } else if (a === '--copy') {
      mode = 'copy';
    } else if (a === '--no-cli') {
      noCli = true;
    } else if (a === '--uninstall') {
      action = 'uninstall';
    } else if (a === '--dry-run') {
      dryRun = true;
    } else if (a === '--project') {
      const p = argv[++i];
      if (!p) {
        console.error('Error: --project requires a directory path');
        process.exit(1);
      }
      targets.push(path.join(path.resolve(p), '.agents', 'skills'));
    } else if (a.startsWith('--') && paths[a.slice(2)]) {
      targets.push(paths[a.slice(2)].skillsDir);
      projectOnly = false;
    } else {
      console.error(`Unknown option: ${a}`);
      printHelp();
      process.exit(1);
    }
  }

  if (allMode) {
    for (const [name, cfg] of Object.entries(paths)) {
      if (name === 'agents' || fs.existsSync(cfg.probe)) targets.push(cfg.skillsDir);
    }
  }

  const uniqueTargets = [...new Set(targets.map((t) => path.resolve(t)))];
  console.log(`AGY-DeepSolve Installer (${process.platform} | Node ${process.version})`);
  for (const dir of uniqueTargets) {
    const dest = path.join(dir, SKILL_NAME);
    if (action === 'uninstall') {
      if (dryRun) console.log(`  [dry-run]   remove ${dest}`);
      else if (removeExisting(dest)) console.log(`  [removed]   ${dest}`);
      else console.log(`  [skipped]   ${dest} (not installed)`);
    } else {
      chmodShellScripts(SKILL_SRC, dryRun);
      linkOrCopyItem(SKILL_SRC, dest, { mode, dryRun });
      if (mode === 'copy') chmodShellScripts(dest, dryRun);
    }
  }

  if (!noCli && !projectOnly) {
    if (action === 'uninstall') uninstallCli({ dryRun });
    else installCli({ mode, dryRun });
  }

  if (action === 'install' && !dryRun) {
    console.log('\nAGY-DeepSolve installed cleanly (zero external npm dependencies).');
    console.log(IS_WIN ? 'Test launcher: deep-solve -Track audit -Repo . -DryRun' : 'Test launcher: deep-solve --track audit --repo . --dry-run');
  }
}

main();
