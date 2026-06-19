#!/usr/bin/env python3
"""
State Sync Detection Script - Detects sync gaps between state files and the manuscript
Usage: python3 auto_sync.py --dir <project_directory>
"""
import argparse, os, sys
from pathlib import Path
import yaml

def load_yaml(path):
    if not os.path.exists(path): return {}
    with open(path, "r", encoding="utf-8") as f: return yaml.safe_load(f) or {}

def check_sync(project_dir):
    pdir = Path(project_dir)
    proj = load_yaml(str(pdir / "novel-project.yaml"))
    current_ch = proj.get("meta", {}).get("current_chapter", 0)
    issues = []

    # 1. characters.yaml — last_appeared lagging
    chars = load_yaml(str(pdir / "state" / "characters.yaml"))
    chars_data = chars.get("characters", {})
    if isinstance(chars_data, dict): chars_list = list(chars_data.values())
    elif isinstance(chars_data, list): chars_list = chars_data
    else: chars_list = []
    stale_chars = []
    for c in chars_list:
        if not isinstance(c, dict): continue
        la = c.get("last_appeared", 0)
        if la == 0 or (current_ch - la > 5):
            stale_chars.append(f"{c.get('name', c.get('id', '?'))}(ch{la})")
    if stale_chars:
        issues.append(f"📋 characters.yaml: {len(stale_chars)} characters lagging >5 chapters or not updated: {', '.join(stale_chars[:5])}{'...' if len(stale_chars)>5 else ''}")

    # 2. threads.yaml — developments latest entry lagging
    thr = load_yaml(str(pdir / "state" / "threads.yaml"))
    threads = thr.get("threads", [])
    if isinstance(threads, dict): threads = list(threads.values())
    stale_threads = []
    for t in threads:
        if not isinstance(t, dict): continue
        devs = t.get("developments", [])
        last_dev_ch = 0
        if isinstance(devs, list) and devs:
            last_dev_ch = max((d.get("chapter", 0) if isinstance(d, dict) else 0) for d in devs)
        if last_dev_ch < current_ch - 5:
            stale_threads.append(f"{t.get('id', '?')}(last ch{last_dev_ch})")
    if stale_threads:
        issues.append(f"🧵 threads.yaml: {len(stale_threads)} threads lagging >5 chapters: {', '.join(stale_threads[:5])}{'...' if len(stale_threads)>5 else ''}")

    # 3. arc-tracker.yaml — recent_patterns latest entry lagging
    arc = load_yaml(str(pdir / "state" / "arc-tracker.yaml"))
    rp = arc.get("recent_patterns", [])
    last_rp_ch = 0
    if rp:
        last_rp_ch = max((r.get("chapter", 0) if isinstance(r, dict) else 0) for r in rp)
    if last_rp_ch < current_ch - 2:
        issues.append(f"📈 arc-tracker.yaml: recent_patterns lagging by {current_ch - last_rp_ch} chapters (last ch{last_rp_ch} / current ch{current_ch})")

    # 4. emotional-debts.yaml — only initial entries
    ed = load_yaml(str(pdir / "state" / "emotional-debts.yaml"))
    debts = ed.get("emotional_debts", ed.get("emotional-debts", []))
    if isinstance(debts, dict): debts = list(debts.values())
    if len(debts) <= 2:
        issues.append(f"💚 emotional-debts.yaml: Only {len(debts)} entries (may be missing new emotional debts)")

    # 5. timeline.yaml — last recorded chapter lagging
    tl = load_yaml(str(pdir / "state" / "timeline.yaml"))
    chapters = tl.get("chapters", [])
    last_tl_ch = 0
    if isinstance(chapters, list) and chapters:
        last_tl_ch = max((c.get("chapter", 0) if isinstance(c, dict) else 0) for c in chapters)
    if last_tl_ch < current_ch - 3:
        issues.append(f"⏱️ timeline.yaml: Lagging by {current_ch - last_tl_ch} chapters (last ch{last_tl_ch} / current ch{current_ch})")

    # 6. Check actual chapter files vs current_ch
    chdir = pdir / "chapters"
    if chdir.exists():
        actual = len([f for f in os.listdir(chdir) if f.startswith("ch") and f.endswith(".md")])
        if actual < current_ch:
            issues.append(f"📁 chapters/: {actual} actual chapters vs {current_ch} in novel-project (missing {current_ch - actual} chapters)")
        elif actual > current_ch:
            issues.append(f"📁 chapters/: {actual} actual chapters vs {current_ch} in novel-project ({actual - current_ch} chapters not registered)")

    return current_ch, issues

def main():
    parser = argparse.ArgumentParser(description="Detect state file sync gaps")
    parser.add_argument("--dir", required=True, help="Project directory")
    args = parser.parse_args()
    if not os.path.isdir(args.dir):
        print(f"❌ Directory does not exist: {args.dir}"); sys.exit(1)
    current_ch, issues = check_sync(args.dir)
    print("=" * 50)
    print(f"📊 Current chapter: {current_ch}")
    print("=" * 50)
    if issues:
        print(f"\n⚠️  Found {len(issues)} sync issues:\n")
        for i, issue in enumerate(issues, 1):
            print(f"  {i}. {issue}")
        print(f"\n💡 Suggestion: Read through lagging chapters → batch update state files → verify with consistency_checker")
    else:
        print("\n✅ All state files are in sync!")
    print()

if __name__ == "__main__":
    main()
