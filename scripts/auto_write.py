#!/usr/bin/env python3
"""
English Novel Auto-Writing Engine - Initialize / Status / Rhythm / Scoring
Works with AI agent: this script handles structure and data, AI handles creativity and writing

Key difference from Chinese novel-copilot: uses English word counting instead of CJK character counting.
Input can be Chinese but the novel is written in English.
"""

import sys
import os
import re
import yaml
import shutil
from pathlib import Path
from datetime import datetime

SKILL_DIR = Path(__file__).parent.parent
TEMPLATES_DIR = SKILL_DIR / "templates"


def load_yaml(path):
    if not os.path.exists(path):
        return {}
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def save_yaml(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        yaml.dump(data, f, allow_unicode=True, default_flow_style=False, sort_keys=False)


def count_english_words(filepath):
    """Count English words in a file. For .md files, skips metadata headers starting with #."""
    with open(filepath, 'r', encoding='utf-8') as f:
        text = f.read()
    # Split on whitespace and filter empty strings
    words = [w for w in text.split() if w.strip()]
    return len(words)


# ──────────────────── Initialization ────────────────────

def cmd_init(args):
    """Initialize an English novel auto-writing project"""
    name = args.get("name", "My Novel")
    base_dir = args.get("dir", os.path.join(os.getcwd(), name))
    mode = args.get("mode", "auto")
    project_dir = Path(base_dir)

    if project_dir.exists() and any(project_dir.iterdir()):
        print(f"Error: directory already exists and is not empty: {project_dir}")
        sys.exit(1)

    # Create directory structure
    (project_dir / "state").mkdir(parents=True)
    (project_dir / "chapters").mkdir(parents=True)
    (project_dir / "outlines").mkdir(parents=True)
    (project_dir / "state").mkdir(parents=True, exist_ok=True)

    # Copy templates
    templates = {
        "novel-project.yaml": project_dir / "novel-project.yaml",
        "characters.yaml": project_dir / "state" / "characters.yaml",
        "world.yaml": project_dir / "state" / "world.yaml",
        "threads.yaml": project_dir / "state" / "threads.yaml",
        "timeline.yaml": project_dir / "state" / "timeline.yaml",
        "automation-config.yaml": project_dir / "automation-config.yaml",
    }

    for tmpl_name, dest in templates.items():
        src = TEMPLATES_DIR / tmpl_name
        if src.exists():
            shutil.copy2(src, dest)
        else:
            save_yaml(str(dest), {})

    # Fill in project name
    project_data = load_yaml(str(project_dir / "novel-project.yaml"))
    project_data.setdefault("meta", {})["title"] = name
    project_data["meta"]["created_at"] = datetime.now().strftime("%Y-%m-%d")
    save_yaml(str(project_dir / "novel-project.yaml"), project_data)

    # Update automation-config mode
    auto_config = load_yaml(str(project_dir / "automation-config.yaml"))
    auto_config["mode"] = mode
    save_yaml(str(project_dir / "automation-config.yaml"), auto_config)

    # Initialize consistency-log
    save_yaml(str(project_dir / "state" / "consistency-log.yaml"), {
        "checks": [],
        "last_check_chapter": 0,
        "last_audit_chapter": 0,
    })

    # Initialize arc-tracker
    save_yaml(str(project_dir / "state" / "arc-tracker.yaml"), {
        "current_arc": 1,
        "current_phase": "Rising",
        "phase_start_chapter": 1,
        "phase_chapters_elapsed": 0,
        "recent_patterns": [],
        "recent_hooks": [],
    })

    # Initialize emotional-debts
    save_yaml(str(project_dir / "state" / "emotional-debts.yaml"), {
        "debts": [],
    })

    print(f"✅ English novel project '{name}' initialized! (mode: {mode})")
    print(f"   Directory: {project_dir}")
    print(f"\nNext steps:")
    if mode == "auto":
        print(f"  Tell the AI: 'Auto-write \"{name}\", opening as follows: [paste opening content in any language]'")
        print(f"  AI will auto-extract characters/world/threads and start the writing loop")
    else:
        print(f"  1. Edit state/characters.yaml to add characters")
        print(f"  2. Edit state/world.yaml to set world-building")
        print(f"  3. Edit state/threads.yaml to add initial threads")
        print(f"  4. Start writing!")


# ──────────────────── Status Query ────────────────────

def cmd_status(args):
    """Query the complete status of an auto-writing project"""
    project_dir = Path(args.get("dir", "."))
    
    project = load_yaml(project_dir / "novel-project.yaml")
    auto_config = load_yaml(project_dir / "automation-config.yaml")
    characters = load_yaml(project_dir / "state" / "characters.yaml").get("characters", [])
    threads = load_yaml(project_dir / "state" / "threads.yaml").get("threads", [])
    arc_tracker = load_yaml(project_dir / "state" / "arc-tracker.yaml")
    consistency_log = load_yaml(project_dir / "state" / "consistency-log.yaml")
    emotional_debts = load_yaml(project_dir / "state" / "emotional-debts.yaml")
    
    meta = project.get("meta", {})
    current_ch = int(meta.get("current_chapter", 0) or 0)
    current_words = int(meta.get("current_words", 0) or 0)
    target_words = int(meta.get("target_words", auto_config.get("target_words", 100000)))
    
    mode = auto_config.get("mode", "manual")
    mode_icon = "🤖" if mode == "auto" else "👤" if mode == "manual" else "⏸️"
    
    print(f"\n{'='*60}")
    print(f"📖 \"{meta.get('title', 'Untitled')}\" — Auto-Writing Status")
    print(f"{'='*60}")
    print(f"\n{mode_icon} Mode: {mode}")
    sprint_config = auto_config.get("sprint", {})
    if sprint_config.get("enabled"):
        sprint_mode = sprint_config.get("mode", "organic")
        print(f"🏃 Sprint mode: ON ({sprint_mode})")
    print(f"📊 Progress: Ch.{current_ch} | {current_words:,} words / {target_words:,} words ({current_words/max(target_words,1)*100:.1f}%)")
    
    # Arc status
    arc_phase = arc_tracker.get("current_phase", "Rising")
    arc_num = arc_tracker.get("current_arc", 1)
    phase_start = arc_tracker.get("phase_start_chapter", 1)
    phase_elapsed = arc_tracker.get("phase_chapters_elapsed", 0)
    print(f"\n🎭 Arc: #{arc_num} | Phase: {arc_phase} (since Ch.{phase_start}, {phase_elapsed} chapters)")
    
    # Recent patterns
    recent = arc_tracker.get("recent_patterns", [])
    if recent:
        print(f"🔄 Recent {len(recent)} ch patterns: {' → '.join(str(p.get('method','')) for p in recent[-5:])}")
    
    recent_hooks = arc_tracker.get("recent_hooks", [])
    if recent_hooks:
        print(f"🎣 Recent {len(recent_hooks)} ch hooks: {' → '.join(str(h.get('type','')) for h in recent_hooks[-5:])}")
    
    # Character status
    alive = sum(1 for c in characters if c.get("status") == "alive")
    dead = sum(1 for c in characters if c.get("status") == "dead")
    print(f"\n👤 Characters: {len(characters)} (alive {alive} | dead {dead})")
    
    # Thread status
    planted = [t for t in threads if t.get("resolved_chapter") is None]
    resolved = [t for t in threads if t.get("resolved_chapter") is not None]
    major_open = [t for t in planted if t.get("importance") == "major"]
    stale = [t for t in major_open if current_ch - int(t.get("planted_chapter", 0) or 0) > 15]
    
    print(f"\n🧵 Threads: {len(threads)} (open {len(planted)} | resolved {len(resolved)})")
    print(f"   ⚠️ Major open: {len(major_open)}")
    if stale:
        print(f"   🕰️ Stale (>15 ch): {len(stale)}")
        for t in stale[:3]:
            desc = t.get("description", "?")[:35]
            print(f"      - {desc}... (planted Ch.{t.get('planted_chapter', '?')})")
    
    # Emotional debts
    debts = emotional_debts.get("debts", [])
    outstanding = [d for d in debts if d.get("status") == "outstanding"]
    print(f"\n💔 Emotional debts: {len(debts)} (outstanding {len(outstanding)})")
    
    # Consistency status
    last_check = consistency_log.get("last_check_chapter", 0)
    last_audit = consistency_log.get("last_audit_chapter", 0)
    checks = consistency_log.get("checks", [])
    recent_errors = 0
    if checks:
        last = checks[-1]
        recent_errors = len(last.get("errors", []))
    
    check_interval = auto_config.get("consistency", {}).get("light_check_interval", 3)
    audit_interval = auto_config.get("consistency", {}).get("deep_audit_interval", 10)
    chapters_since_check = current_ch - last_check if last_check else current_ch
    chapters_since_audit = current_ch - last_audit if last_audit else current_ch
    
    print(f"\n🔍 Consistency: last check Ch.{last_check} ({chapters_since_check} ch ago)")
    print(f"          last audit Ch.{last_audit} ({chapters_since_audit} ch ago)")
    print(f"          check interval {check_interval} ch | audit interval {audit_interval} ch")
    if recent_errors:
        print(f"          ⚠️ Last check had {recent_errors} errors")
    
    # Endgame management
    endgame_start = int(target_words * auto_config.get("endgame", {}).get("begin_at_percent", 80) / 100)
    if current_words >= endgame_start:
        print(f"\n🏁 Endgame management active (triggers at {auto_config.get('endgame', {}).get('begin_at_percent', 80)}%)")
        unres_major = len(major_open)
        if unres_major > 0:
            print(f"   ⚠️ Still {unres_major} major threads open")
    else:
        remaining = endgame_start - current_words
        print(f"\n📅 Distance to endgame: {remaining:,} words")
    
    print(f"\n{'='*60}")


# ──────────────────── Word Count ────────────────────

def cmd_wordcount(args):
    """Scan all chapters, count English words and optionally update novel-project.yaml"""
    project_dir = Path(args.get("dir", "."))
    update = args.get("update", False)

    chapters_dir = project_dir / "chapters"
    if not chapters_dir.exists():
        print(f"❌ Chapters directory not found: {chapters_dir}")
        sys.exit(1)

    # Scan all chapter files (.md and .txt)
    chapter_files = sorted(
        [f for f in chapters_dir.iterdir() if f.suffix in ('.md', '.txt')],
        key=lambda f: f.name
    )

    if not chapter_files:
        print(f"⚠️ Chapters directory is empty: {chapters_dir}")
        sys.exit(0)

    # Count words per chapter
    total_words = 0
    chapter_counts = []
    for f in chapter_files:
        count = count_english_words(str(f))
        chapter_counts.append((f.name, count))
        total_words += count

    chapter_count = len(chapter_files)
    avg_words = total_words / chapter_count if chapter_count else 0

    # Read target words
    project = load_yaml(project_dir / "novel-project.yaml")
    auto_config = load_yaml(project_dir / "automation-config.yaml")
    meta = project.get("meta", {})
    target_words = int(meta.get("target_words", auto_config.get("target_words", 100000)))
    old_words = int(meta.get("current_words", 0) or 0)

    deviation = total_words - target_words
    deviation_pct = (deviation / target_words * 100) if target_words else 0

    # Print summary
    print(f"\n{'='*60}")
    print(f"📊 Word Count — \"{meta.get('title', 'Untitled')}\"")
    print(f"{'='*60}")
    print(f"\n  📄 Chapters: {chapter_count}")
    print(f"  📝 Total words: {total_words:,}")

    if old_words != total_words:
        diff = total_words - old_words
        sign = "+" if diff > 0 else ""
        print(f"  🔄 Difference from record: {sign}{diff:,} words (recorded: {old_words:,})")
    else:
        print(f"  ✅ Matches record: {old_words:,} words")

    print(f"  📏 Average per chapter: {avg_words:,.0f} words")
    print(f"  🎯 Target words: {target_words:,}")

    if deviation >= 0:
        print(f"  📈 Over target: +{deviation:,} words (+{deviation_pct:.1f}%)")
    else:
        print(f"  📉 Under target: {deviation:,} words ({deviation_pct:.1f}%)")

    # Chapter details
    print(f"\n{'─'*60}")
    print(f"  Chapter details:")
    for name, count in chapter_counts:
        bar_len = min(30, max(1, int(count // (max(avg_words, 1) // 10 + 1))))
        bar = "█" * bar_len
        print(f"    {name:<30} {count:>6,} words  {bar}")

    # Update mode
    if update:
        project.setdefault("meta", {})["current_words"] = total_words
        save_yaml(str(project_dir / "novel-project.yaml"), project)
        print(f"\n  ✅ Updated novel-project.yaml: current_words → {total_words:,}")
    else:
        print(f"\n  🔍 DRY RUN — use --update to write to novel-project.yaml")

    print(f"\n{'='*60}")


# ──────────────────── Rhythm Calculation ────────────────────

def cmd_rhythm(args):
    """Calculate current rhythm state and recommend divergence patterns for next chapter"""
    project_dir = Path(args.get("dir", "."))
    
    project = load_yaml(project_dir / "novel-project.yaml")
    auto_config = load_yaml(project_dir / "automation-config.yaml")
    
    # Sprint mode skip check
    if auto_config.get("sprint", {}).get("enabled") and auto_config.get("sprint", {}).get("skip_rhythm"):
        print("⏩ Sprint mode active — rhythm analysis skipped. Follow volume outline.")
        return
    
    threads = load_yaml(project_dir / "state" / "threads.yaml").get("threads", [])
    characters = load_yaml(project_dir / "state" / "characters.yaml").get("characters", [])
    arc_tracker = load_yaml(project_dir / "state" / "arc-tracker.yaml")
    
    meta = project.get("meta", {})
    current_ch = int(meta.get("current_chapter", 0) or 0)
    current_phase = arc_tracker.get("current_phase", "Rising")
    recent_patterns = arc_tracker.get("recent_patterns", [])
    recent_hooks = arc_tracker.get("recent_hooks", [])
    
    rhythm_config = auto_config.get("rhythm", {})
    arc_phases = rhythm_config.get("arc_phases", {})
    
    print(f"\n{'='*60}")
    print(f"🎭 Rhythm Analysis — Ch.{current_ch + 1} Planning")
    print(f"{'='*60}")
    
    # Current phase info
    phase_cfg = arc_phases.get(current_phase, {})
    print(f"\n📍 Current phase: {current_phase}")
    print(f"   Expected chapters: {phase_cfg.get('min', '?')}-{phase_cfg.get('max', '?')} (ideal {phase_cfg.get('ideal', '?')})")
    
    # Tension detection
    print(f"\n📊 Tension Analysis:")
    
    # Consecutive high tension detection
    if recent_patterns:
        consecutive_high = 0
        for p in reversed(recent_patterns):
            if p.get("tension", 0) >= 8:
                consecutive_high += 1
            else:
                break
        if consecutive_high >= rhythm_config.get("max_consecutive_high_tension", 2):
            print(f"   ⚠️ {consecutive_high} consecutive high-tension chapters, recommend 1 chapter buffer")
        
        consecutive_low = 0
        for p in reversed(recent_patterns):
            if p.get("tension", 0) < 4:
                consecutive_low += 1
            else:
                break
        if consecutive_low >= rhythm_config.get("max_consecutive_low_tension", 3):
            print(f"   ⚠️ {consecutive_low} consecutive low-tension chapters, next chapter must use high-drive pattern")
    
    # Hook repetition detection
    if len(recent_hooks) >= 2 and recent_hooks[-1].get("type") == recent_hooks[-2].get("type"):
        print(f"   ⚠️ 2 consecutive chapters with same hook type ({recent_hooks[-1].get('type')}), must change type")
    
    # Recommended patterns
    phase_recommendations = {
        "Rising": ["D3", "D6", "D12"],
        "Escalation": ["D1", "D2", "D7", "D10", "D12"],
        "False Climax": ["D8", "D4"],
        "Second Rise": ["D5", "D7", "D9", "D10", "D11"],
        "True Climax": ["D4", "D8", "D9", "D13", "D14"],
        "Falling": ["D6", "D13"],
    }
    
    # Handle transition phase names
    base_phase = current_phase
    for known_phase in phase_recommendations:
        if known_phase in current_phase:
            base_phase = known_phase
            break
    
    recommended = phase_recommendations.get(base_phase, [])
    used_recent = [p.get("method", "") for p in recent_patterns[-3:]] if recent_patterns else []
    fresh_recommended = [r for r in recommended if r not in used_recent]
    
    if current_phase != base_phase:
        print(f"\n📍 Note: Phase '{current_phase}' will use '{base_phase}' recommendations")
    
    if fresh_recommended:
        print(f"\n💡 Recommended patterns (suitable for {base_phase} + not recently used):")
        for m in fresh_recommended:
            print(f"   ✅ {m}")
    
    if recommended:
        print(f"\n📋 All suitable patterns for {base_phase}: {', '.join(recommended)}")
    
    if not recommended:
        print(f"\n⚠️ No recommendations found for '{current_phase}'. Known phases: {', '.join(phase_recommendations.keys())}")
        print(f"   Suggestion: Change arc-tracker.yaml current_phase to one of the known phases")
    
    # Stale threads
    current_ch_for_threads = current_ch if current_ch else 0
    stale_threads = [t for t in threads 
                     if t.get("resolved_chapter") is None 
                     and t.get("importance") == "major"
                     and current_ch_for_threads - int(t.get("planted_chapter", 0) or 0) > rhythm_config.get("stale_thread_threshold", 15)]
    
    if stale_threads:
        print(f"\n🧵 Stale threads (>{rhythm_config.get('stale_thread_threshold', 15)} ch without progress):")
        for t in stale_threads[:5]:
            desc = t.get("description", "?")[:40]
            print(f"   ⚡ {t.get('id', '?')}: {desc}...")
    
    # Absent characters
    absent_chars = [c for c in characters 
                    if c.get("status") == "alive" 
                    and c.get("last_appeared") 
                    and current_ch_for_threads - int(c.get("last_appeared", 0) or 0) > rhythm_config.get("absent_char_threshold", 20)]
    
    if absent_chars:
        print(f"\n👤 Long-absent characters (>{rhythm_config.get('absent_char_threshold', 20)} ch since appearance):")
        for c in absent_chars[:5]:
            last = c.get("last_appeared", "?")
            print(f"   👋 {c.get('name', '?')} (last seen Ch.{last})")
    
    print(f"\n{'='*60}")


# ──────────────────── Direction Scoring ────────────────────

def cmd_score(args):
    """Score candidate directions (input from AI's divergence output)

    Supports two scoring modes:
      --mode 7dim (default): 7-dimension scoring, format: method,7 dimension scores (8 fields)
      --mode 3dim: 3-dimension simplified scoring, format: method,3 dimension scores (4 fields)
    """
    project_dir = Path(args.get("dir", "."))
    auto_config = load_yaml(project_dir / "automation-config.yaml")
    
    # Sprint mode skip check
    if auto_config.get("sprint", {}).get("enabled") and auto_config.get("sprint", {}).get("skip_score"):
        print("⏩ Sprint mode active — score calculation skipped. Use narrative judgment.")
        return
    
    arc_tracker = load_yaml(project_dir / "state" / "arc-tracker.yaml")
    
    # Determine scoring mode
    mode = args.get("mode", "") or auto_config.get("selection", {}).get("scoring_mode", "7dim")
    if mode not in ("7dim", "3dim"):
        print(f"⚠️ Unknown scoring mode '{mode}', using default 7dim")
        mode = "7dim"
    
    # ── 7dim mode ──
    if mode == "7dim":
        weights = auto_config.get("selection", {}).get("weights", {
            "rhythm_fit": 0.25,
            "drive_intensity": 0.20,
            "thread_advancement": 0.15,
            "emotional_utilization": 0.15,
            "consistency_score": 0.10,
            "novelty": 0.10,
            "hook_strength": 0.05,
        })
        
        directions = []
        i = 0
        while True:
            key = f"d{i+1}"
            if key not in args:
                break
            parts = args[key].split(",")
            if len(parts) < 8:
                print(f"⚠️ Direction {i+1} insufficient data, skipping (need 8 values: method,7 dimensions)")
                i += 1
                continue
            directions.append({
                "method": parts[0].strip(),
                "rhythm_fit": float(parts[1]),
                "drive_intensity": float(parts[2]),
                "thread_advancement": float(parts[3]),
                "emotional_utilization": float(parts[4]),
                "consistency_score": float(parts[5]),
                "novelty": float(parts[6]),
                "hook_strength": float(parts[7]),
            })
            i += 1
        
        if not directions:
            print("Usage: auto_write.py score --dir . --mode 7dim --d1 'D7,5,4,3,3,5,4' --d2 'D1,3,4,5,3,4,3'")
            print("Format: method,rhythm_fit,drive_intensity,thread_advancement,emotional_utilization,consistency_score,novelty,hook_strength")
            return
        
        selection_config = auto_config.get("selection", {})
        merge_threshold = float(selection_config.get("merge_threshold", 0.5))
        min_score = float(selection_config.get("min_score", 2.5))
        
        print(f"\n{'='*60}")
        print(f"📊 Direction Scoring Results (7dim)")
        print(f"{'='*60}")
        
        scored = []
        for i, d in enumerate(directions):
            score = (
                weights.get("rhythm_fit", 0.25) * d["rhythm_fit"] +
                weights.get("drive_intensity", 0.20) * d["drive_intensity"] +
                weights.get("thread_advancement", 0.15) * d["thread_advancement"] +
                weights.get("emotional_utilization", 0.15) * d["emotional_utilization"] +
                weights.get("consistency_score", 0.10) * d["consistency_score"] +
                weights.get("novelty", 0.10) * d["novelty"] +
                weights.get("hook_strength", 0.05) * d["hook_strength"]
            )
            
            # Veto check
            vetoed = False
            veto_reason = ""
            
            if d["consistency_score"] <= 1:
                vetoed = True
                veto_reason = "Consistency risk too high"
            
            recent_patterns = arc_tracker.get("recent_patterns", [])
            recent_methods = [p.get("method", "") for p in recent_patterns[-3:]]
            if recent_methods.count(d["method"]) >= selection_config.get("veto", {}).get("repeat_pattern_limit", 3):
                vetoed = True
                veto_reason = f"Same pattern {d['method']} used {selection_config.get('veto', {}).get('repeat_pattern_limit', 3)} consecutive times"
            
            scored.append({
                "index": i + 1,
                "method": d["method"],
                "score": round(score, 2),
                "vetoed": vetoed,
                "veto_reason": veto_reason,
                "details": d,
            })
        
        scored.sort(key=lambda x: x["score"], reverse=True)
        
        for rank, s in enumerate(scored, 1):
            veto_mark = " ❌ VETO" if s["vetoed"] else ""
            star_count = min(5, max(1, int(s["score"])))
            stars = "★" * star_count + "☆" * (5 - star_count)
            print(f"\n  #{rank} {s['method']} — {stars} [{s['score']}pts]{veto_mark}")
            d = s["details"]
            print(f"     Rhythm{d['rhythm_fit']} | Drive{d['drive_intensity']} | Thread{d['thread_advancement']} | Emotion{d['emotional_utilization']}")
            print(f"     Safety{d['consistency_score']} | Novelty{d['novelty']} | Hook{d['hook_strength']}")
            if s["vetoed"]:
                print(f"     Veto reason: {s['veto_reason']}")
        
        viable = [s for s in scored if not s["vetoed"]]
        if not viable:
            print(f"\n⚠️ All directions vetoed, please re-diverge or adjust parameters")
        elif viable[0]["score"] < min_score:
            print(f"\n⚠️ Top score {viable[0]['score']} below quality line {min_score}, direction quality insufficient")
            print(f"   Suggestion: adjust rhythm phase / re-diverge / consider merging directions")
        else:
            best = viable[0]
            if len(viable) >= 2 and best["score"] - viable[1]["score"] < merge_threshold:
                print(f"\n🔀 Suggestion: Merge TOP2 ({best['method']} + {viable[1]['method']}), gap only {best['score'] - viable[1]['score']:.2f}")
            else:
                print(f"\n✅ Selected: {best['method']} [{best['score']}pts]")
        
        print(f"\n{'='*60}")
    
    # ── 3dim mode ──
    elif mode == "3dim":
        weights_3dim = {
            "rhythm_fit": 0.40,
            "thread_drive": 0.35,
            "safety_novelty": 0.25,
        }
        
        directions = []
        i = 0
        while True:
            key = f"d{i+1}"
            if key not in args:
                break
            parts = args[key].split(",")
            if len(parts) < 4:
                print(f"⚠️ Direction {i+1} insufficient data, skipping (need 4 values: method,3 dimensions)")
                i += 1
                continue
            directions.append({
                "method": parts[0].strip(),
                "rhythm_fit": float(parts[1]),
                "thread_drive": float(parts[2]),
                "safety_novelty": float(parts[3]),
            })
            i += 1
        
        if not directions:
            print("Usage: auto_write.py score --dir . --mode 3dim --d1 'D7,4,5,4' --d2 'D10,5,3,4'")
            print("Format: method,rhythm_fit,thread_drive,safety_novelty")
            return
        
        selection_config = auto_config.get("selection", {})
        merge_threshold = float(selection_config.get("merge_threshold", 0.5))
        min_score = float(selection_config.get("min_score", 2.5))
        
        print(f"\n{'='*60}")
        print(f"📊 Direction Scoring Results (3dim)")
        print(f"{'='*60}")
        
        scored = []
        for i, d in enumerate(directions):
            score = (
                weights_3dim["rhythm_fit"] * d["rhythm_fit"] +
                weights_3dim["thread_drive"] * d["thread_drive"] +
                weights_3dim["safety_novelty"] * d["safety_novelty"]
            )
            
            vetoed = False
            veto_reason = ""
            
            if d["safety_novelty"] <= 1:
                vetoed = True
                veto_reason = "Consistency risk too high"
            
            recent_patterns = arc_tracker.get("recent_patterns", [])
            recent_methods = [p.get("method", "") for p in recent_patterns[-3:]]
            if recent_methods.count(d["method"]) >= selection_config.get("veto", {}).get("repeat_pattern_limit", 3):
                vetoed = True
                veto_reason = f"Same pattern {d['method']} used too many consecutive times"
            
            scored.append({
                "index": i + 1,
                "method": d["method"],
                "score": round(score, 2),
                "vetoed": vetoed,
                "veto_reason": veto_reason,
                "details": d,
            })
        
        scored.sort(key=lambda x: x["score"], reverse=True)
        
        for rank, s in enumerate(scored, 1):
            veto_mark = " ❌ VETO" if s["vetoed"] else ""
            star_count = min(5, max(1, int(s["score"])))
            stars = "★" * star_count + "☆" * (5 - star_count)
            print(f"\n  #{rank} {s['method']} — {stars} [{s['score']}pts]{veto_mark}")
            d = s["details"]
            print(f"     Rhythm{d['rhythm_fit']} | ThreadDrive{d['thread_drive']} | SafetyNovelty{d['safety_novelty']}")
            if s["vetoed"]:
                print(f"     Veto reason: {s['veto_reason']}")
        
        viable = [s for s in scored if not s["vetoed"]]
        if not viable:
            print(f"\n⚠️ All directions vetoed, please re-diverge or adjust parameters")
        elif viable[0]["score"] < min_score:
            print(f"\n⚠️ Top score {viable[0]['score']} below quality line {min_score}")
        else:
            best = viable[0]
            if len(viable) >= 2 and best["score"] - viable[1]["score"] < merge_threshold:
                print(f"\n🔀 Suggestion: Merge TOP2 ({best['method']} + {viable[1]['method']}), gap only {best['score'] - viable[1]['score']:.2f}")
            else:
                print(f"\n✅ Selected: {best['method']} [{best['score']}pts]")
        
        print(f"\n{'='*60}")


# ──────────────────── Consistency Gate ────────────────────

def cmd_gate(args):
    """Determine if consistency check should be triggered"""
    project_dir = Path(args.get("dir", "."))
    auto_config = load_yaml(project_dir / "automation-config.yaml")
    project = load_yaml(project_dir / "novel-project.yaml")
    consistency_log = load_yaml(project_dir / "state" / "consistency-log.yaml")
    arc_tracker = load_yaml(project_dir / "state" / "arc-tracker.yaml")
    
    meta = project.get("meta", {})
    current_ch = int(meta.get("current_chapter", 0) or 0)
    
    consistency_config = auto_config.get("consistency", {})
    light_interval = int(consistency_config.get("light_check_interval", 3))
    deep_interval = int(consistency_config.get("deep_audit_interval", 10))
    
    last_check = int(consistency_log.get("last_check_chapter", 0) or 0)
    last_audit = int(consistency_log.get("last_audit_chapter", 0) or 0)
    
    checks = consistency_log.get("checks", [])
    last_had_errors = False
    if checks and checks[-1].get("errors"):
        last_had_errors = len(checks[-1]["errors"]) > 0
    
    should_check = False
    check_type = "none"
    reasons = []
    
    if current_ch - last_check >= light_interval:
        should_check = True
        check_type = "check"
        reasons.append(f"{current_ch - last_check} chapters since last check (interval {light_interval})")
    
    if current_ch - last_audit >= deep_interval:
        should_check = True
        check_type = "audit"
        reasons.append(f"{current_ch - last_audit} chapters since last audit (interval {deep_interval})")
    
    if last_had_errors:
        should_check = True
        if check_type != "audit":
            check_type = "check"
        reasons.append("Last check had unconfirmed errors")
    
    current_phase = arc_tracker.get("current_phase", "Rising")
    phase_start_ch = int(arc_tracker.get("phase_start_chapter", 1) or 1)
    if current_ch > phase_start_ch:
        if current_ch - phase_start_ch <= 1:
            should_check = True
            check_type = "audit"
            reasons.append(f"Just entered {current_phase} phase")
    
    print(f"\n{'='*60}")
    print(f"🚦 Consistency Gate — Ch.{current_ch}")
    print(f"{'='*60}")
    
    if should_check:
        print(f"\n✅ Check triggered! Type: {check_type}")
        print(f"   Reasons:")
        for r in reasons:
            print(f"   - {r}")
        print(f"\n   Execute:")
        if check_type == "audit":
            print(f"   python3 scripts/consistency_checker.py audit {project_dir}")
        else:
            print(f"   python3 scripts/consistency_checker.py check {project_dir}")
    else:
        print(f"\n⏭️ Skip check, continue writing")
        print(f"   Next check: Ch.{last_check + light_interval} ({last_check + light_interval - current_ch} chapters away)")
        print(f"   Next audit: Ch.{last_audit + deep_interval} ({last_audit + deep_interval - current_ch} chapters away)")
    
    print(f"\n{'='*60}")


# ──────────────────── Termination Check ────────────────────

def cmd_terminate(args):
    """Check if auto-writing loop should terminate"""
    project_dir = Path(args.get("dir", "."))
    auto_config = load_yaml(project_dir / "automation-config.yaml")
    project = load_yaml(project_dir / "novel-project.yaml")
    threads = load_yaml(project_dir / "state" / "threads.yaml").get("threads", [])
    arc_tracker = load_yaml(project_dir / "state" / "arc-tracker.yaml")
    
    meta = project.get("meta", {})
    current_ch = int(meta.get("current_chapter", 0) or 0)
    current_words = int(meta.get("current_words", 0) or 0)
    target_words = int(meta.get("target_words", auto_config.get("target_words", 100000)))
    target_chapters = auto_config.get("target_chapters")
    
    endgame_config = auto_config.get("endgame", {})
    selection_config = auto_config.get("selection", {})
    
    should_terminate = False
    reasons = []
    
    if current_words >= target_words:
        should_terminate = True
        reasons.append(f"Word count reached: {current_words:,} / {target_words:,}")
    
    if target_chapters and current_ch >= int(target_chapters):
        should_terminate = True
        reasons.append(f"Chapter count reached: {current_ch} / {target_chapters}")
    
    major_open = [t for t in threads if t.get("importance") == "major" and t.get("resolved_chapter") is None]
    current_phase = arc_tracker.get("current_phase", "Rising")
    if not major_open and current_phase == "Falling":
        should_terminate = True
        reasons.append("All major threads resolved + currently in Falling phase")
    
    print(f"\n{'='*60}")
    print(f"🏁 Termination Check — Ch.{current_ch}")
    print(f"{'='*60}")
    
    if should_terminate:
        print(f"\n✅ Termination condition met!")
        for r in reasons:
            print(f"   ✓ {r}")
        print(f"\n📖 Writing complete!")
        print(f"   Total chapters: {current_ch}")
        print(f"   Total words: {current_words:,}")
        print(f"   Unresolved major threads: {len(major_open)}")
        if major_open:
            print(f"   ⚠️ Still unresolved:")
            for t in major_open:
                print(f"      - {t.get('description', '?')[:40]}...")

        # Auto-generate ePub on completion
        try:
            gen_script = Path(__file__).parent / "generate_epub.py"
            if gen_script.exists():
                import subprocess
                print(f"\n📚 Auto-generating ePub...")
                result = subprocess.run(
                    [sys.executable, str(gen_script), str(project_dir)],
                    capture_output=True, text=True, timeout=120
                )
                if result.returncode == 0:
                    print(f"   {result.stdout.strip()}")
                else:
                    print(f"   ⚠️ ePub generation failed: {result.stderr.strip()}")
            else:
                print(f"\n   💡 Tip: Run generate_epub.py to create an ePub file")
        except Exception as e:
            print(f"   ⚠️ ePub generation error: {e}")
    else:
        progress = current_words / max(target_words, 1) * 100
        print(f"\n⏩ Continue writing")
        print(f"   Progress: {progress:.1f}% ({current_words:,}/{target_words:,} words)")
        print(f"   Current phase: {current_phase}")
        print(f"   Unresolved major threads: {len(major_open)}")
    
    print(f"\n{'='*60}")


# ──────────────────── CLI ────────────────────

def cmd_epub(args):
    """Generate ePub file for the novel project"""
    import subprocess
    project_dir = Path(args.get("dir", "."))
    gen_script = Path(__file__).parent / "generate_epub.py"
    if not gen_script.exists():
        print("Error: generate_epub.py not found in scripts directory")
        sys.exit(1)
    cmd = [sys.executable, str(gen_script), str(project_dir)]
    if args.get("output"):
        cmd.append(args["output"])
    result = subprocess.run(cmd, timeout=120)
    sys.exit(result.returncode)


def main():
    if len(sys.argv) < 2:
        print("English Novel Auto-Writing Engine - Usage:")
        print("  init   --name NAME --dir DIR [--mode auto|manual]  Initialize project")
        print("  status --dir DIR                                   Query full status")
        print("  wordcount --dir DIR [--update]                    Count words (dry run / update)")
        print("  rhythm --dir DIR                                   Rhythm analysis + pattern recommendations")
        print("  score  --dir DIR [--mode 7dim|3dim] --d1 '...'      Score directions")
        print("  gate   --dir DIR                                   Consistency gate check")
        print("  terminate --dir DIR                                Termination condition check")
        print("  epub   --dir DIR [--output PATH]                   Generate ePub file")
        sys.exit(0)
    
    command = sys.argv[1]
    
    # Parse arguments
    args = {}
    i = 2
    while i < len(sys.argv):
        if sys.argv[i].startswith("--"):
            key = sys.argv[i][2:]
            if i + 1 < len(sys.argv) and not sys.argv[i + 1].startswith("--"):
                args[key] = sys.argv[i + 1]
                i += 2
            else:
                args[key] = True
                i += 1
        else:
            i += 1
    
    if command == "init":
        cmd_init(args)
    elif command == "status":
        cmd_status(args)
    elif command == "wordcount":
        cmd_wordcount(args)
    elif command == "rhythm":
        cmd_rhythm(args)
    elif command == "score":
        cmd_score(args)
    elif command == "gate":
        cmd_gate(args)
    elif command == "terminate":
        cmd_terminate(args)
    elif command == "epub":
        cmd_epub(args)
    else:
        print(f"Unknown command: {command}")
        sys.exit(1)


if __name__ == "__main__":
    main()
