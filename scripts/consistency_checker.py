#!/usr/bin/env python3
"""Long Novel Logic Consistency Checker - with duplicate suggestion suppression"""

import argparse, os, sys, re
import yaml
from pathlib import Path

def load_yaml(path):
    if not os.path.exists(path): return {}
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f) or {}

def save_yaml(path, data):
    with open(path, "w", encoding="utf-8") as f:
        yaml.dump(data, f, allow_unicode=True, default_flow_style=False, sort_keys=False)

class ConsistencyChecker:
    def __init__(self, project_dir):
        self.project_dir = Path(project_dir)
        self.state_dir = self.project_dir / "state"
        _chars_raw = load_yaml(self.state_dir / "characters.yaml").get("characters", {})
        self.characters = list(_chars_raw.values()) if isinstance(_chars_raw, dict) else _chars_raw
        self.world = load_yaml(self.state_dir / "world.yaml")
        self.threads = load_yaml(self.state_dir / "threads.yaml").get("threads", [])
        self.timeline = load_yaml(self.state_dir / "timeline.yaml")
        self.project = load_yaml(self.project_dir / "novel-project.yaml")
        self.errors, self.warnings, self.suggestions = [], [], []
        self.log_path = self.project_dir / "consistency-log.yaml"
        self.current_chapter = int(self.project.get("meta", {}).get("current_chapter", 0) or 0)

    def check_all(self):
        self.check_dead_character_actions()
        self.check_world_rule_violations()
        self.check_item_duplication()
        self.check_location_consistency()
        self.check_forgotten_threads()
        self.check_absent_characters()
        self.check_power_progression()
        self.check_character_traits()
        self.check_tension_flatness()
        self.check_narrative_fatigue()
        return {"errors": self.errors, "warnings": self.warnings, "suggestions": self.suggestions}

    def check_dead_character_actions(self):
        for c in self.characters:
            if c.get("status") == "dead" and c.get("is_truly_dead", True):
                la, dc = c.get("last_appeared"), c.get("death_chapter")
                if la and dc and int(la or 0) > int(dc or 0):
                    self.errors.append({"rule": "R1_DeadCharacterAction",
                        "message": f"🔴 '{c['name']}' died in chapter {dc}, but still active in chapter {la}", "severity": "hard"})

    def check_world_rule_violations(self):
        for rule in self.world.get("rules", []):
            if rule.get("severity") != "hard": continue
            desc, rid = rule.get("description", ""), rule.get("id", "")
            if "resurrection" in desc.lower() or "resurrection" in rid:
                for c in self.characters:
                    if c.get("status") == "dead" and not c.get("is_truly_dead", True):
                        ok = any(s.get("planted_chapter", 0) < c.get("death_chapter", 999)
                                 for s in c.get("secrets", []))
                        if not ok:
                            self.errors.append({"rule": "R2_WorldRule",
                                "message": f"🔴 '{c['name']}' is not truly dead but lacks foreshadowing", "severity": "hard"})
            if "speed" in desc.lower() or "breakthrough" in desc.lower() or "cultivation" in desc.lower():
                for c in self.characters:
                    for _ in c.get("power_changes", []):
                        if "at least" in desc.lower():
                            self.warnings.append({"rule": "W3_PowerSurge",
                                "message": f"🟡 '{c['name']}' power change needs confirmation: {desc}", "severity": "soft"})

    def check_item_duplication(self):
        owned = {}
        for item in self.world.get("items", []):
            owner = item.get("current_owner", "")
            if owner:
                n = item["name"]
                if n in owned and owned[n] != owner:
                    self.errors.append({"rule": "R3_DuplicateItemOwnership",
                        "message": f"🔴 Item '{n}' is held by both '{owned[n]}' and '{owner}'", "severity": "hard"})
                owned[n] = owner
        ci = {}
        for c in self.characters:
            for n in c.get("inventory", []):
                if n in ci and ci[n] != c["name"]:
                    self.errors.append({"rule": "R3_DuplicateItemOwnership",
                        "message": f"🔴 Item '{n}' is in both '{ci[n]}' and '{c['name']}' inventory", "severity": "hard"})
                ci[n] = c["name"]

    def check_location_consistency(self):
        for c in self.characters:
            if c.get("status") != "alive": continue
            lc = int(c.get("last_appeared", 0) or 0)
            if lc == 0 or lc >= self.current_chapter: continue
            loc = c.get("location", "")
            for g in self.world.get("geography", []):
                if g.get("name") == loc and g.get("status") == "destroyed":
                    dc = int(g.get("destroyed_chapter", 0) or 0)
                    if dc and lc > dc:
                        self.errors.append({"rule": "R4_LocationConflict",
                            "message": f"🔴 '{c['name']}' is at '{loc}', which was destroyed in chapter {dc}", "severity": "hard"})

    def check_forgotten_threads(self):
        for t in self.threads:
            if t.get("resolved_chapter") is not None or t.get("importance") != "major": continue
            planted = int(t.get("planted_chapter", 0) or 0)
            devs = t.get("developments", []) or []
            gap = self.current_chapter - planted
            desc = t.get("description", "")[:30]
            if gap > 30 and not devs:
                self.warnings.append({"rule": "W1_ForgottenThread",
                    "message": f"🟡 Major thread '{desc}...' has had no progress for {gap} chapters", "severity": "soft"})
            elif gap > 50 and not devs:
                self.errors.append({"rule": "W1_ForgottenThread",
                    "message": f"🔴 Major thread '{desc}...' has zero progress for {gap} chapters — abandonment risk", "severity": "hard"})
            exp = t.get("expected_resolve_by")
            if exp and self.current_chapter > exp:
                self.warnings.append({"rule": "W1_OverdueThread",
                    "message": f"🟡 Thread '{desc}...' past expected resolution chapter ({exp})", "severity": "soft"})

    def check_absent_characters(self):
        for c in self.characters:
            if c.get("status") != "alive": continue
            last = int(c.get("last_appeared", 0) or 0)
            if last and self.current_chapter - last > 20:
                self.warnings.append({"rule": "W2_AbsentCharacter",
                    "message": f"🟡 '{c['name']}' has not appeared for {self.current_chapter - last} chapters", "severity": "soft"})

    def check_power_progression(self):
        hard_time = [r for r in self.world.get("power_system", {}).get("rules", [])
                     if r.get("severity") == "hard" and ("year" in r.get("description", "").lower() or "time" in r.get("description", "").lower())]
        if not hard_time: return
        for c in self.characters:
            for ch in c.get("power_changes", []):
                for r in hard_time:
                    self.warnings.append({"rule": "W3_PowerCheck",
                        "message": f"🟡 '{c['name']}' power needs confirmation: {ch}, rule: {r['description']}", "severity": "soft"})

    def check_character_traits(self):
        for c in self.characters:
            if not c.get("key_traits"):
                self.suggestions.append({"rule": "S_CharacterAnchor", "entity": c.get("id", c["name"]),
                    "message": f"🟢 '{c['name']}' lacks key_traits — suggest adding to prevent characterization drift"})

    def check_tension_flatness(self):
        """W_tension_flat: Detect flat tension arcs and abrupt shifts from arc-tracker.yaml."""
        arc_tracker_path = self.state_dir / "arc-tracker.yaml"
        arc_data = load_yaml(arc_tracker_path)
        recent = arc_data.get("recent_patterns", [])
        if not recent:
            return

        # Extract (chapter, tension) pairs, sorted by chapter
        tension_seq = []
        for entry in recent:
            ch = entry.get("chapter")
            t = entry.get("tension")
            if ch is not None and t is not None:
                try:
                    tension_seq.append((int(ch), int(t)))
                except (ValueError, TypeError):
                    continue
        tension_seq.sort(key=lambda x: x[0])

        if not tension_seq:
            return

        # Check consecutive same-tension runs
        run_start = 0
        for i in range(1, len(tension_seq)):
            if tension_seq[i][1] != tension_seq[run_start][1]:
                run_len = i - run_start
                if run_len >= 5:
                    self.errors.append({"rule": "W_tension_flat",
                        "message": f"🔴 Tension severely flat — reader engagement at risk. "
                                   f"{run_len} consecutive chapters at tension level {tension_seq[run_start][1]} "
                                   f"(ch{tension_seq[run_start][0]}–ch{tension_seq[i-1][0]}).",
                        "severity": "hard"})
                elif run_len >= 3:
                    self.warnings.append({"rule": "W_tension_flat",
                        "message": f"🟡 Tension flat: {run_len} consecutive chapters at tension level "
                                   f"{tension_seq[run_start][1]}. Consider varying intensity.",
                        "severity": "soft"})
                run_start = i

        # Also check final run
        run_len = len(tension_seq) - run_start
        if run_len >= 5:
            self.errors.append({"rule": "W_tension_flat",
                "message": f"🔴 Tension severely flat — reader engagement at risk. "
                           f"{run_len} consecutive chapters at tension level {tension_seq[run_start][1]} "
                           f"(ch{tension_seq[run_start][0]}–ch{tension_seq[-1][0]}).",
                "severity": "hard"})
        elif run_len >= 3:
            self.warnings.append({"rule": "W_tension_flat",
                "message": f"🟡 Tension flat: {run_len} consecutive chapters at tension level "
                           f"{tension_seq[run_start][1]}. Consider varying intensity.",
                "severity": "soft"})

        # Check abrupt tension jumps > 4 between adjacent chapters
        for i in range(1, len(tension_seq)):
            diff = abs(tension_seq[i][1] - tension_seq[i-1][1])
            if diff > 4:
                ch_a = tension_seq[i-1][0]
                ch_b = tension_seq[i][0]
                self.warnings.append({"rule": "W_tension_flat",
                    "message": f"🟡 Abrupt tension shift between ch{ch_a} and ch{ch_b} "
                               f"(Δ={diff}). Consider a transition chapter.",
                    "severity": "soft"})

    def check_narrative_fatigue(self):
        """W_narrative_fatigue: Detect system notification fatigue and 'eyes' overuse."""
        chapters_dir = self.project_dir / "chapters"
        if not chapters_dir.is_dir():
            return

        # Collect chapter files, sorted naturally
        chapter_files = sorted(
            [f for f in chapters_dir.iterdir() if f.is_file() and f.suffix == ".md"],
            key=lambda f: f.name
        )
        if not chapter_files:
            return

        # Only analyze the last 8 chapters
        recent_chapters = chapter_files[-8:]

        system_notif_patterns = [
            r"\*\*QUEST", r"\*\*AFFECTION", r"\*\*LEVEL", r"\*\*THREAT",
            r"\*\*REWARD", r"\*\*SYSTEM", r"\*\*ROMANCE", r"\*\*BOND",
        ]
        system_re = re.compile("|".join(system_notif_patterns), re.IGNORECASE)
        eyes_re = re.compile(r"\beyes\b", re.IGNORECASE)

        chapters_with_notif_endings = []
        chapter_eyes_counts = []

        for ch_path in recent_chapters:
            try:
                text = ch_path.read_text(encoding="utf-8")
            except (OSError, UnicodeDecodeError):
                continue

            # Check last 30 lines for system notification patterns
            lines = text.splitlines()
            last_lines = lines[-30:] if len(lines) >= 30 else lines
            ends_with_notif = any(system_re.search(line) for line in last_lines)
            if ends_with_notif:
                # Extract chapter number from filename like ch003.md or ch3.md
                ch_num = ch_path.stem
                chapters_with_notif_endings.append(ch_num)

            # Count "eyes" occurrences (whole word, case-insensitive)
            eyes_count = len(eyes_re.findall(text))
            if eyes_count > 4:
                ch_num = ch_path.stem
                chapter_eyes_counts.append((ch_num, eyes_count))

        # Check fatigue among the last 5 chapters (subset of the 8 we read)
        # We need to know which of the last 5 end with notifications
        # recent_chapters[-5:] are the last 5
        last5 = recent_chapters[-5:]
        last5_names = {f.stem for f in last5}
        notif_in_last5 = [c for c in chapters_with_notif_endings if c in last5_names]
        n_notif = len(notif_in_last5)

        if n_notif >= 4:
            self.errors.append({"rule": "W_narrative_fatigue",
                "message": f"🔴 Severe narrative fatigue — system notification endings are becoming predictable. "
                           f"{n_notif}/5 recent chapters end with system notifications. Force variety.",
                "severity": "hard"})
        elif n_notif >= 3:
            self.warnings.append({"rule": "W_narrative_fatigue",
                "message": f"🟡 Narrative device fatigue: {n_notif}/5 recent chapters end with system notifications. "
                           f"Vary your chapter endings.",
                "severity": "soft"})

        # Check "eyes" frequency
        for ch_num, eyes_count in chapter_eyes_counts:
            if eyes_count > 6:
                self.errors.append({"rule": "W_narrative_fatigue",
                    "message": f"🔴 {ch_num} overuses 'eyes' ({eyes_count} occurrences) — "
                               f"find alternative descriptions.",
                    "severity": "hard"})
            elif eyes_count > 4:
                self.warnings.append({"rule": "W_narrative_fatigue",
                    "message": f"🟡 {ch_num} has {eyes_count} 'eyes' mentions (threshold: 4). "
                               f"Vary visual description.",
                    "severity": "soft"})

    # -- Deep Audit --
    def audit(self):
        self.check_all()
        self._audit_thread_coverage()
        self._audit_relationship_symmetry()
        self._audit_pacing()
        return {"errors": self.errors, "warnings": self.warnings, "suggestions": self.suggestions}

    def _audit_thread_coverage(self):
        if not self.threads: return
        total = len(self.threads)
        res = sum(1 for t in self.threads if t.get("resolved_chapter") is not None)
        maj = sum(1 for t in self.threads if t.get("importance") == "major")
        maj_r = sum(1 for t in self.threads if t.get("importance") == "major" and t.get("resolved_chapter"))
        self.suggestions.append({"rule": "S_ThreadCoverage", "entity": "all",
            "message": f"🟢 Threads: {total} total, {res} resolved; {maj} major, {maj_r} resolved"})

    def _audit_relationship_symmetry(self):
        for c in self.characters:
            rels = c.get("relationships", {})
            if isinstance(rels, list):
                # list of dict format
                for rel in rels:
                    tid = rel.get("target", "")
                    target = next((x for x in self.characters if x.get("id") == tid), None)
                    if not target:
                        self.warnings.append({"rule": "W_DanglingRelation",
                            "message": f"🟡 '{c['name']}' has a relationship with '{tid}' but that character is not in the database", "severity": "soft"})
                        continue
                    rev = next((r for r in target.get("relationships", []) if r.get("target") == c.get("id")), None)
                    if not rev:
                        self.suggestions.append({"rule": "S_RelationshipSymmetry", "entity": f"{c.get('id', c['name'])}→{tid}",
                            "message": f"🟢 '{c['name']}' →'{rel['type']}'→ '{target['name']}', reverse relationship not set"})
            elif isinstance(rels, dict):
                # dict format: key=target_id, value=description
                for tid, desc in rels.items():
                    target = next((x for x in self.characters if x.get("id") == tid or x.get("name") == tid), None)
                    if not target:
                        continue
                    target_rels = target.get("relationships", {})
                    if isinstance(target_rels, dict):
                        rev = target_rels.get(c.get("id") or c.get("name"), None)
                    else:
                        rev = None
                    if not rev:
                        self.suggestions.append({"rule": "S_RelationshipSymmetry", "entity": f"{c.get('id', c['name'])}→{tid}",
                            "message": f"🟢 '{c['name']}' →'{desc}'→ '{target['name']}', reverse relationship not set"})

    def _audit_pacing(self):
        chapters = self.timeline.get("chapters", [])
        if len(chapters) < 3: return
        low = 0
        for ch in chapters:
            cnt = len(ch.get("events", []))
            num = ch.get("chapter", 0)
            low = low + 1 if cnt == 0 else 0
            if low >= 5:
                self.warnings.append({"rule": "W_SlowPacing",
                    "message": f"🟡 Chapters {num-low+1}-{num} have {low} consecutive chapters with no events", "severity": "soft"})

    # -- Duplicate Suggestion Suppression --
    def load_seen(self):
        return load_yaml(self.log_path).get("seen_suggestions", {})

    def update_seen(self, seen):
        """Update seen_suggestions: increment count, persist to consistency-log.yaml"""
        for s in self.suggestions:
            rule, entity = s["rule"], s.get("entity", "")
            seen.setdefault(rule, {})
            if entity in seen[rule]:
                seen[rule][entity]["count"] = seen[rule][entity].get("count", 0) + 1
                seen[rule][entity]["last_seen_chapter"] = self.current_chapter
            else:
                seen[rule][entity] = {"count": 1, "first_seen_chapter": self.current_chapter,
                                      "last_seen_chapter": self.current_chapter}
        log = load_yaml(self.log_path)
        log["seen_suggestions"] = seen
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        save_yaml(str(self.log_path), log)
        return seen

    def apply_suppression(self, seen, threshold=3, rule_fold=5):
        """Mark 🟢 suggestions repeated ≥threshold times as _suppressed; fold same-rule suggestions >rule_fold into a summary"""
        # Phase 1: entity-level suppression
        for s in self.suggestions:
            entry = seen.get(s["rule"], {}).get(s.get("entity", ""), {})
            if entry.get("count", 0) >= threshold:
                s["_suppressed"] = True
        # Phase 2: Rule-level folding — if same rule has >rule_fold suggestions, suppress all but a summary line
        rule_counts = {}
        for s in self.suggestions:
            if not s.get("_suppressed"):
                rule_counts[s["rule"]] = rule_counts.get(s["rule"], 0) + 1
        folded_rules = {r for r, c in rule_counts.items() if c > rule_fold}
        if folded_rules:
            # Mark all of that rule as suppressed, add one summary
            for s in self.suggestions:
                if s["rule"] in folded_rules and not s.get("_suppressed"):
                    s["_suppressed"] = True
            for rule in folded_rules:
                cnt = rule_counts[rule]
                self.suggestions.append({
                    "rule": rule, "entity": "_folded",
                    "message": f"🟢 [{rule}] {cnt} similar suggestions folded (use --verbose to see all)",
                    "_folded": True
                })
        # Build summary
        rule_sup = {}
        for s in self.suggestions:
            if s.get("_suppressed") and not s.get("_folded"):
                rule_sup[s["rule"]] = rule_sup.get(s["rule"], 0) + 1
        total = sum(rule_sup.values())
        parts = [f"{r}×{c}" for r, c in rule_sup.items()]
        summary = f"🟢 {total} suggestions suppressed (seen {threshold}+ times): {', '.join(parts)}" if total else ""
        return [], total, summary


def print_report(result, verbose=False):
    errors, warnings = result.get("errors", []), result.get("warnings", [])
    all_suggestions, summary = result.get("suggestions", []), result.get("suppressed_summary", "")

    print("\n" + "=" * 60 + "\n📋 Logic Consistency Check Report\n" + "=" * 60)

    if errors:
        print(f"\n🔴 Hard Conflicts ({len(errors)} items)\n" + "-" * 40)
        for e in errors: print(f"  [{e['rule']}] {e['message']}")

    if warnings:
        print(f"\n🟡 Soft Warnings ({len(warnings)} items)\n" + "-" * 40)
        for w in warnings: print(f"  [{w['rule']}] {w['message']}")

    shown = all_suggestions if verbose else [s for s in all_suggestions if not s.get("_suppressed") or s.get("_folded")]
    if shown:
        extra = ", including suppressed" if verbose and summary else ""
        print(f"\n🟢 Suggestions ({len(shown)} items{extra})\n" + "-" * 40)
        for s in shown:
            tag = " [suppressed]" if s.get("_suppressed") else ""
            print(f"  [{s['rule']}] {s['message']}{tag}")

    if summary and not verbose: print(f"  {summary}")
    if not errors and not warnings: print("\n✅ No logic conflicts found — state is consistent!")

    print(f"\n{'=' * 60}\nSummary: 🔴 {len(errors)} | 🟡 {len(warnings)} | 🟢 {len(all_suggestions)}\n" + "=" * 60 + "\n")
    return len(errors)


def main():
    parser = argparse.ArgumentParser(description="Long Novel Logic Consistency Checker")
    parser.add_argument("command", choices=["check", "audit"], help="check=quick check, audit=deep review")
    parser.add_argument("project_dir", help="Project directory")
    parser.add_argument("--verbose", action="store_true", help="Show all suggestions (including suppressed)")
    args = parser.parse_args()
    if not os.path.isdir(args.project_dir):
        print(f"Error: Directory does not exist: {args.project_dir}"); sys.exit(1)

    checker = ConsistencyChecker(args.project_dir)
    seen = checker.load_seen()
    result = checker.check_all() if args.command == "check" else checker.audit()

    seen = checker.update_seen(seen)
    visible, sup_count, summary = checker.apply_suppression(seen)
    result["suggestions"] = checker.suggestions  # includes _suppressed markers
    result["suppressed_summary"] = summary

    error_count = print_report(result, verbose=args.verbose)
    sys.exit(1 if error_count > 0 else 0)


if __name__ == "__main__":
    main()
