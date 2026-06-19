#!/usr/bin/env python3
"""
Chapter Commit Script - One-click update of all post-chapter state files
Replaces 4-6 manual patch operations after each chapter is written.

Key difference from Chinese version: uses English word counting.

Supports two modes:
  Single:  commit_chapter.py --dir DIR --chapter N --title "Title" [options]
  Batch:   commit_chapter.py --batch FIRST LAST --dir DIR
"""

import argparse
import os
import re
import sys
from pathlib import Path

import yaml


def load_yaml(path):
    """Load YAML file, return empty dict if missing."""
    if not os.path.exists(path):
        return {}
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def save_yaml(path, data):
    """Save data to YAML file with proper Unicode handling."""
    os.makedirs(os.path.dirname(path) if os.path.dirname(path) else ".", exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        yaml.dump(data, f, allow_unicode=True, default_flow_style=False, sort_keys=False)


def count_english_words(filepath):
    """Count English words in a file."""
    with open(filepath, "r", encoding="utf-8") as f:
        text = f.read()
    words = [w for w in text.split() if w.strip()]
    return len(words)


def parse_thread_advance(spec):
    """Parse --thread-advance value like 'T015:developed,T018:resolved:42'."""
    advances = []
    for part in spec.split(","):
        part = part.strip()
        if not part:
            continue
        tokens = part.split(":")
        tid = tokens[0]
        action = tokens[1] if len(tokens) > 1 else "developed"
        extra = tokens[2] if len(tokens) > 2 else None
        advances.append({"id": tid, "action": action, "extra": extra})
    return advances


def infer_tension_from_text(text):
    """Infer tension level (1-10) from chapter content keywords.

    High tension (8-9): combat/fight/attack/blood/death/died/killed
    Low tension (2-3):  quiet/calm/peace/sleep/laugh/smile
    Default (5):        no strong keywords detected
    """
    text_lower = text.lower()

    high_keywords = ["combat", "fight", "attack", "blood", "death", "died", "killed"]
    low_keywords = ["quiet", "calm", "peace", "sleep", "laugh", "smile"]

    high_count = sum(1 for kw in high_keywords if kw in text_lower)
    low_count = sum(1 for kw in low_keywords if kw in text_lower)

    if high_count > low_count:
        return 9 if high_count >= 3 else 8
    elif low_count > high_count:
        return 2 if low_count >= 3 else 3
    else:
        return 5


def extract_title_from_file(filepath):
    """Extract title from the first line of a chapter file.

    Expected format: '# Chapter N: Title'
    Returns the title string, or empty string if not parseable.
    """
    try:
        with open(filepath, "r", encoding="utf-8") as f:
            first_line = f.readline().strip()
    except (OSError, IOError):
        return ""

    # Match '# Chapter N: Title' or '# Chapter N - Title' etc.
    m = re.match(r"^#\s+Chapter\s+\d+\s*[:\-–—]\s*(.+)$", first_line, re.IGNORECASE)
    if m:
        return m.group(1).strip()
    # Fallback: return whatever follows the heading marker
    m = re.match(r"^#\s+(.+)$", first_line)
    if m:
        return m.group(1).strip()
    return ""


def commit_chapter(args):
    project_dir = Path(args.dir)
    chapter = args.chapter
    words = args.words or 0
    pattern = args.pattern or ""
    hook = args.hook or ""
    tension = args.tension if args.tension is not None else 5

    # Auto-discover chapter file when --count-words not provided
    if not args.count_words:
        auto_path = project_dir / "chapters" / f"ch{chapter:03d}.md"
        if auto_path.exists():
            args.count_words = str(auto_path)
            print(f"📖 Auto-discovered chapter file: {auto_path}")

    # --count-words overrides --words
    if args.count_words:
        filepath = args.count_words
        if not os.path.isabs(filepath):
            filepath = str(project_dir / filepath)
        if os.path.exists(filepath):
            words = count_english_words(filepath)
        else:
            print(f"⚠️  Word count file not found: {filepath}, using --words value {words}")

    dry = args.dry_run
    changes = []

    # ── 1. novel-project.yaml ──
    proj_path = str(project_dir / "novel-project.yaml")
    proj = load_yaml(proj_path)
    if proj:
        meta = proj.setdefault("meta", {})
        old_ch = meta.get("current_chapter", 0)
        old_words = meta.get("current_words", 0)
        meta["current_chapter"] = chapter
        meta["current_words"] = (int(old_words) if old_words else 0) + words
        changes.append(f"novel-project.yaml: current_chapter {old_ch} → {chapter}")
        changes.append(f"novel-project.yaml: current_words {old_words} → {meta['current_words']} (+{words})")
        if not dry:
            save_yaml(proj_path, proj)
    else:
        print(f"⚠️  Skipping novel-project.yaml (not found)")

    # ── 2. arc-tracker.yaml ──
    arc_path = str(project_dir / "state" / "arc-tracker.yaml")
    arc = load_yaml(arc_path)
    if arc:
        old_elapsed = arc.get("phase_chapters_elapsed", 0)
        arc["phase_chapters_elapsed"] = int(old_elapsed) + 1
        changes.append(f"arc-tracker.yaml: phase_chapters_elapsed {old_elapsed} → {arc['phase_chapters_elapsed']}")

        rp = arc.setdefault("recent_patterns", [])
        rp.append({"chapter": chapter, "method": pattern, "tension": tension})
        arc["recent_patterns"] = rp[-5:]
        changes.append(f"arc-tracker.yaml: recent_patterns += ch{chapter} {pattern} T{tension}")

        rh = arc.setdefault("recent_hooks", [])
        rh.append({"chapter": chapter, "type": hook})
        arc["recent_hooks"] = rh[-5:]
        changes.append(f"arc-tracker.yaml: recent_hooks += ch{chapter} {hook}")

        if not dry:
            save_yaml(arc_path, arc)
    else:
        print(f"⚠️  Skipping arc-tracker.yaml (not found)")

    # ── 3. threads.yaml (optional) ──
    if args.thread_advance:
        thr_path = str(project_dir / "state" / "threads.yaml")
        thr = load_yaml(thr_path)
        if thr and "threads" in thr:
            advances = parse_thread_advance(args.thread_advance)
            for adv in advances:
                tid = adv["id"]
                thread = next((t for t in thr["threads"] if t.get("id") == tid), None)
                if not thread:
                    print(f"⚠️  Thread {tid} not found, skipping")
                    continue
                if adv["action"] == "developed":
                    devs = thread.setdefault("developments", [])
                    devs.append({"chapter": chapter, "event": "advanced"})
                    thread["developments"] = devs
                    changes.append(f"threads.yaml: {tid} developed at ch{chapter}")
                elif adv["action"] == "resolved":
                    ch_resolved = int(adv["extra"]) if adv["extra"] else chapter
                    thread["resolved_chapter"] = ch_resolved
                    thread["resolved_how"] = f"resolved in ch{ch_resolved}"
                    changes.append(f"threads.yaml: {tid} resolved at ch{ch_resolved}")
            if not dry:
                save_yaml(thr_path, thr)
        else:
            print(f"⚠️  Skipping threads.yaml (not found or no threads list)")

    # ── 4. consistency-log.yaml ──
    con_path = str(project_dir / "state" / "consistency-log.yaml")
    con = load_yaml(con_path)
    if con:
        auto_path = str(project_dir / "automation-config.yaml")
        auto_cfg = load_yaml(auto_path)
        interval = int(auto_cfg.get("consistency", {}).get("light_check_interval", 3)) if auto_cfg else 3

        old_last = con.get("last_check_chapter", 0)
        if chapter % interval == 0:
            con["last_check_chapter"] = chapter
            changes.append(f"consistency-log.yaml: last_check_chapter {old_last} → {chapter} (check due)")
        else:
            changes.append(f"consistency-log.yaml: check not due (ch{chapter} not multiple of {interval})")

        if not dry:
            save_yaml(con_path, con)
    else:
        print(f"⚠️  Skipping consistency-log.yaml (not found)")

    # ── Summary ──
    mode = "🔍 DRY RUN" if dry else "✅ COMMITTED"
    print(f"\n{'='*50}")
    print(f"{mode} — Chapter {chapter} commit")
    print(f"{'='*50}")
    for c in changes:
        print(f"  {c}")
    print(f"{'='*50}\n")


def commit_batch(args):
    """Batch-commit a range of chapters from FIRST to LAST (inclusive)."""
    project_dir = Path(args.dir)
    first = args.batch[0]
    last = args.batch[1]
    dry = args.dry_run

    if first > last:
        print(f"❌ Error: batch range FIRST ({first}) must be ≤ LAST ({last})")
        sys.exit(1)

    chapters_dir = project_dir / "chapters"
    if not chapters_dir.is_dir():
        print(f"❌ Error: chapters directory not found: {chapters_dir}")
        sys.exit(1)

    # ── 1. Discover chapter files and collect info ──
    chapter_info = []   # list of (chapter_num, title, word_count, tension, filepath)
    warnings = []
    total_words = 0

    for ch_num in range(first, last + 1):
        ch_path = chapters_dir / f"ch{ch_num:03d}.md"
        if not ch_path.exists():
            # Try without zero-padding
            ch_path = chapters_dir / f"ch{ch_num}.md"
            if not ch_path.exists():
                warnings.append(f"ch{ch_num} file not found, skipping")
                continue

        title = extract_title_from_file(str(ch_path))
        word_count = count_english_words(str(ch_path))

        # Read full text for tension inference
        try:
            with open(ch_path, "r", encoding="utf-8") as f:
                full_text = f.read()
        except OSError:
            full_text = ""
        tension = infer_tension_from_text(full_text)

        chapter_info.append((ch_num, title, word_count, tension, str(ch_path)))
        total_words += word_count

    if not chapter_info:
        print(f"❌ Error: no chapter files found in range {first}–{last}")
        sys.exit(1)

    # ── 2. Update novel-project.yaml ──
    proj_path = str(project_dir / "novel-project.yaml")
    proj = load_yaml(proj_path)
    proj_changes = []
    if proj:
        meta = proj.setdefault("meta", {})
        old_ch = meta.get("current_chapter", 0)
        old_words = meta.get("current_words", 0)
        new_ch = last  # set to LAST in batch
        new_words = (int(old_words) if old_words else 0) + total_words
        meta["current_chapter"] = new_ch
        meta["current_words"] = new_words
        proj_changes.append(f"current_chapter {old_ch} → {new_ch}")
        proj_changes.append(f"current_words {old_words} → {new_words} (+{total_words})")
        if not dry:
            save_yaml(proj_path, proj)
    else:
        warnings.append("novel-project.yaml not found, skipped")

    # ── 3. Update arc-tracker.yaml ──
    arc_path = str(project_dir / "state" / "arc-tracker.yaml")
    arc = load_yaml(arc_path)
    arc_changes = []
    if arc:
        old_elapsed = arc.get("phase_chapters_elapsed", 0)
        arc["phase_chapters_elapsed"] = int(old_elapsed) + len(chapter_info)
        arc_changes.append(f"phase_chapters_elapsed {old_elapsed} → {arc['phase_chapters_elapsed']}")

        rp = arc.setdefault("recent_patterns", [])
        rh = arc.setdefault("recent_hooks", [])

        for ch_num, title, word_count, tension, _ in chapter_info:
            # Infer a reasonable pattern based on tension level
            if tension >= 8:
                pattern = "D5+D9"   # high divergence pattern
            elif tension >= 6:
                pattern = "D5"      # moderate divergence
            else:
                pattern = "D1-D3"   # low divergence / calm pattern

            # Infer a reasonable hook type based on tension level
            if tension >= 8:
                hook = "danger"
            elif tension >= 6:
                hook = "anxiety"
            elif tension >= 4:
                hook = "mystery"
            else:
                hook = "rest"

            rp.append({"chapter": ch_num, "method": pattern, "tension": tension})
            rh.append({"chapter": ch_num, "type": hook})
            arc_changes.append(f"ch{ch_num}: pattern={pattern}, tension={tension}, hook={hook}")

        # Keep only last 5 entries
        arc["recent_patterns"] = rp[-5:]
        arc["recent_hooks"] = rh[-5:]

        if not dry:
            save_yaml(arc_path, arc)
    else:
        warnings.append("arc-tracker.yaml not found, skipped")

    # ── 4. Update consistency-log.yaml ──
    con_path = str(project_dir / "state" / "consistency-log.yaml")
    con = load_yaml(con_path)
    con_changes = []
    if con:
        auto_path_cfg = str(project_dir / "automation-config.yaml")
        auto_cfg = load_yaml(auto_path_cfg)
        interval = int(auto_cfg.get("consistency", {}).get("light_check_interval", 3)) if auto_cfg else 3

        old_last_con = con.get("last_check_chapter", 0)
        # Find the highest chapter in range that is a multiple of interval
        check_chapter = None
        for ch_num, *_ in reversed(chapter_info):
            if ch_num % interval == 0:
                check_chapter = ch_num
                break
        if check_chapter is not None:
            con["last_check_chapter"] = check_chapter
            con_changes.append(f"last_check_chapter {old_last_con} → {check_chapter} (check due)")
        else:
            con_changes.append(f"no consistency check due in range (interval={interval})")

        if not dry:
            save_yaml(con_path, con)
    else:
        warnings.append("consistency-log.yaml not found, skipped")

    # ── Summary ──
    mode = "🔍 DRY RUN" if dry else "✅ COMMITTED"
    print(f"\n{'='*60}")
    print(f"{mode} — Batch commit chapters {first}–{last}")
    print(f"{'='*60}")

    print(f"\n  Chapters processed: {len(chapter_info)}")
    for ch_num, title, word_count, tension, _ in chapter_info:
        title_display = f": {title}" if title else ""
        print(f"    Ch{ch_num:03d}{title_display} — {word_count} words, tension={tension}")

    print(f"\n  Total words added: {total_words}")

    if proj_changes:
        print(f"\n  📄 novel-project.yaml:")
        for c in proj_changes:
            print(f"    {c}")

    if arc_changes:
        print(f"\n  📈 arc-tracker.yaml:")
        for c in arc_changes:
            print(f"    {c}")

    if con_changes:
        print(f"\n  📋 consistency-log.yaml:")
        for c in con_changes:
            print(f"    {c}")

    if warnings:
        print(f"\n  ⚠️  Warnings:")
        for w in warnings:
            print(f"    {w}")

    print(f"\n{'='*60}\n")


def main():
    parser = argparse.ArgumentParser(
        description="Chapter commit: one-click update of all post-chapter state files"
    )
    parser.add_argument("--dir", required=True, help="Novel project directory")

    # Single-chapter mode
    parser.add_argument("--chapter", type=int, default=None, help="Chapter number (single-chapter mode)")
    parser.add_argument("--title", default="", help="Chapter title (for records only)")
    parser.add_argument("--words", type=int, default=0, help="Word count for this chapter")
    parser.add_argument("--count-words", metavar="FILE",
                        help="Auto-count English words from chapter file (overrides --words)")

    # Batch mode
    parser.add_argument("--batch", type=int, nargs=2, metavar=("FIRST", "LAST"),
                        help="Batch commit chapters FIRST through LAST (mutually exclusive with --chapter)")

    # Per-chapter options (all optional with sensible defaults)
    parser.add_argument("--pattern", default=None,
                        help="Divergence pattern, e.g. D5+D9 (default: auto in batch, empty in single)")
    parser.add_argument("--hook", default=None,
                        help="Hook type, e.g. anxiety (default: auto in batch, empty in single)")
    parser.add_argument("--tension", type=int, default=None,
                        help="Tension level 1-10 (default: 5 in single, auto-inferred in batch)")
    parser.add_argument("--thread-advance", default=None,
                        help="Thread advances, format: T015:developed,T018:resolved:42")

    parser.add_argument("--dry-run", action="store_true", help="Show changes only, don't write")
    args = parser.parse_args()

    # ── Validate mode ──
    if args.batch and args.chapter is not None:
        parser.error("--batch and --chapter are mutually exclusive. Use one or the other.")

    if args.batch:
        commit_batch(args)
    elif args.chapter is not None:
        # Apply defaults for optional per-chapter fields
        if args.pattern is None:
            args.pattern = ""
        if args.hook is None:
            args.hook = ""
        if args.tension is None:
            args.tension = 5
        if args.thread_advance is None:
            args.thread_advance = ""

        if not args.words and not args.count_words:
            print("⚠️  Please provide --words or --count-words")

        commit_chapter(args)
    else:
        parser.error("Either --chapter or --batch is required.")


if __name__ == "__main__":
    main()
