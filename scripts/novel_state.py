#!/usr/bin/env python3
"""
Novel State Engine - Initialize/query/update novel project state
"""

import sys
import os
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


def cmd_init(args):
    """Initialize novel project"""
    name = args.get("name", "My Novel")
    base_dir = args.get("dir", os.path.join(os.getcwd(), name))
    project_dir = Path(base_dir)
    
    if project_dir.exists() and any(project_dir.iterdir()):
        print(f"Error: Directory already exists and is not empty: {project_dir}")
        sys.exit(1)
    
    # Create directory structure
    (project_dir / "state").mkdir(parents=True)
    (project_dir / "chapters").mkdir(parents=True)
    (project_dir / "outlines").mkdir(parents=True)
    
    # Copy templates
    templates = {
        "novel-project.yaml": project_dir / "novel-project.yaml",
        "characters.yaml": project_dir / "state" / "characters.yaml",
        "world.yaml": project_dir / "state" / "world.yaml",
        "threads.yaml": project_dir / "state" / "threads.yaml",
        "timeline.yaml": project_dir / "state" / "timeline.yaml",
    }
    
    for tmpl_name, dest in templates.items():
        src = TEMPLATES_DIR / tmpl_name
        if src.exists():
            shutil.copy2(src, dest)
        else:
            # Generate empty template
            save_yaml(str(dest), {})
    
    # Fill in project name
    project_data = load_yaml(str(project_dir / "novel-project.yaml"))
    project_data.setdefault("meta", {})["title"] = name
    project_data["meta"]["created_at"] = datetime.now().strftime("%Y-%m-%d")
    save_yaml(str(project_dir / "novel-project.yaml"), project_data)
    
    print(f"✅ Novel project '{name}' initialized!")
    print(f"   Directory: {project_dir}")
    print(f"\nNext steps:")
    print(f"  1. Edit state/characters.yaml to add characters")
    print(f"  2. Edit state/world.yaml to set world-building")
    print(f"  3. Edit state/threads.yaml to add initial threads")
    print(f"  4. Start writing!")


def cmd_list(args):
    """List project status overview"""
    project_dir = Path(args.get("dir", "."))
    project = load_yaml(project_dir / "novel-project.yaml")
    characters = load_yaml(project_dir / "state" / "characters.yaml").get("characters", [])
    threads = load_yaml(project_dir / "state" / "threads.yaml").get("threads", [])
    
    meta = project.get("meta", {})
    print(f"\n📖 \"{meta.get('title', 'Untitled')}\"")
    print(f"   Progress: Chapter {meta.get('current_chapter', 0)} / {meta.get('current_words', 0)} words")
    print(f"   Target: {meta.get('target_words', '?')} words")
    
    # Character status
    alive = sum(1 for c in characters if c.get("status") == "alive")
    dead = sum(1 for c in characters if c.get("status") == "dead")
    missing = sum(1 for c in characters if c.get("status") == "missing")
    print(f"\n👤 Characters: {len(characters)} total (alive {alive} | dead {dead} | missing {missing})")
    
    if dead:
        print("   💀 Deceased:", ", ".join(c["name"] for c in characters if c.get("status") == "dead"))
    if missing:
        print("   ❓ Missing:", ", ".join(c["name"] for c in characters if c.get("status") == "missing"))
    
    # Threads
    planted = sum(1 for t in threads if t.get("resolved_chapter") is None)
    resolved = sum(1 for t in threads if t.get("resolved_chapter") is not None)
    major_open = sum(1 for t in threads if t.get("importance") == "major" and t.get("resolved_chapter") is None)
    print(f"\n🧵 Threads: {len(threads)} total (unresolved {planted} | resolved {resolved})")
    if major_open:
        print(f"   ⚠️ Major unresolved: {major_open}")
    
    # Long-stalled threads
    current_ch = int(meta.get("current_chapter", 0) or 0)
    stale = [t for t in threads if t.get("resolved_chapter") is None 
             and current_ch - int(t.get("planted_chapter", 0) or 0) > 20
             and t.get("importance") == "major"]
    if stale:
        print("   🕰️ Long-stalled:")
        for t in stale:
            print(f"      - {t.get('description', '?')[:40]}... (planted in chapter {t.get('planted_chapter', '?')})")


def cmd_character(args):
    """Character operations"""
    project_dir = Path(args.get("dir", "."))
    state_file = project_dir / "state" / "characters.yaml"
    data = load_yaml(str(state_file))
    characters = data.get("characters", [])
    
    action = args.get("action", "list")
    
    if action == "list":
        if not characters:
            print("Character database is empty")
            return
        print(f"\n👤 Character List ({len(characters)} total)")
        print("-" * 50)
        for c in characters:
            status_icon = {"alive": "🟢", "dead": "💀", "missing": "❓", "sealed": "🔒"}.get(c.get("status", ""), "❔")
            print(f"  {status_icon} {c.get('name', '?')} [{c.get('id', '?')}]")
            print(f"     Status: {c.get('status', '?')} | Location: {c.get('location', 'Unknown')} | Last appeared: Chapter {c.get('last_appeared', '?')}")
            if c.get("key_traits"):
                print(f"     Traits: {', '.join(c['key_traits'][:3])}")
    
    elif action == "add":
        new_char = {
            "id": args.get("id", ""),
            "name": args.get("name", ""),
            "aliases": args.get("aliases", []),
            "status": "alive",
            "death_chapter": None,
            "death_cause": None,
            "death_witnesses": [],
            "is_truly_dead": True,
            "location": args.get("location", ""),
            "condition": "normal",
            "condition_note": "",
            "abilities": args.get("abilities", []),
            "power_level": args.get("power_level", ""),
            "power_changes": [],
            "relationships": [],
            "inventory": [],
            "inventory_history": [],
            "key_traits": args.get("key_traits", []),
            "speech_pattern": args.get("speech_pattern", ""),
            "secrets": [],
            "first_appeared": args.get("chapter", 0),
            "last_appeared": args.get("chapter", 0),
            "total_appearances": 1,
            "notes": "",
        }
        characters.append(new_char)
        data["characters"] = characters
        save_yaml(str(state_file), data)
        print(f"✅ Character '{new_char['name']}' added")
    
    elif action == "kill":
        char_id = args.get("id", "")
        chapter = args.get("chapter", 0)
        cause = args.get("cause", "")
        for c in characters:
            if c["id"] == char_id:
                c["status"] = "dead"
                c["death_chapter"] = chapter
                c["death_cause"] = cause
                c["is_truly_dead"] = True
                data["characters"] = characters
                save_yaml(str(state_file), data)
                print(f"💀 Character '{c['name']}' died in chapter {chapter} ({cause})")
                return
        print(f"Error: Character '{char_id}' not found")


def cmd_threads(args):
    """Thread operations"""
    project_dir = Path(args.get("dir", "."))
    state_file = project_dir / "state" / "threads.yaml"
    data = load_yaml(str(state_file))
    threads = data.get("threads", [])
    
    action = args.get("action", "list")
    
    if action == "list":
        if not threads:
            print("Thread database is empty")
            return
        print(f"\n🧵 Thread List ({len(threads)} total)")
        print("-" * 50)
        for t in threads:
            resolved = "✅" if t.get("resolved_chapter") else "⏳"
            importance = {"major": "🔴", "minor": "🟡", "easter_egg": "🟣"}.get(t.get("importance", ""), "⚪")
            print(f"  {resolved} {importance} {t.get('description', '?')[:40]}...")
            print(f"     Planted: Chapter {t.get('planted_chapter', '?')}" + 
                  (f" | Resolved: Chapter {t['resolved_chapter']}" if t.get("resolved_chapter") else ""))
    
    elif action == "add":
        new_thread = {
            "id": args.get("id", ""),
            "description": args.get("description", ""),
            "category": args.get("category", ""),
            "planted_chapter": args.get("chapter", 0),
            "planted_context": args.get("context", ""),
            "planted_by": args.get("characters", []),
            "developments": [],
            "resolved_chapter": None,
            "resolved_how": "",
            "importance": args.get("importance", "minor"),
            "urgency": args.get("urgency", "normal"),
            "expected_resolve_by": args.get("expected_resolve_by", None),
            "related_threads": [],
            "related_characters": args.get("characters", []),
            "notes": "",
        }
        threads.append(new_thread)
        data["threads"] = threads
        save_yaml(str(state_file), data)
        print(f"✅ Thread planted: {new_thread['description'][:30]}...")
    
    elif action == "resolve":
        thread_id = args.get("id", "")
        chapter = args.get("chapter", 0)
        how = args.get("how", "")
        for t in threads:
            if t["id"] == thread_id:
                t["resolved_chapter"] = chapter
                t["resolved_how"] = how
                data["threads"] = threads
                save_yaml(str(state_file), data)
                print(f"✅ Thread '{t['description'][:30]}...' resolved in chapter {chapter}")
                return
        print(f"Error: Thread '{thread_id}' not found")


def main():
    if len(sys.argv) < 2:
        print("Novel State Engine - Usage:")
        print("  init   --name NAME --dir DIR    Initialize novel project")
        print("  list   --dir DIR                View project overview")
        print("  char   --dir DIR --action list  Character operations")
        print("  thread --dir DIR --action list  Thread operations")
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
    elif command == "list":
        cmd_list(args)
    elif command in ("char", "character"):
        cmd_character(args)
    elif command == "thread":
        cmd_threads(args)
    else:
        print(f"Unknown command: {command}")
        sys.exit(1)


if __name__ == "__main__":
    main()
