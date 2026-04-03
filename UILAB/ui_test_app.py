import argparse
import csv
import datetime as dt
import json
import os
import random
import time
from dataclasses import dataclass, field
from typing import Dict, List, Set


VALID_MODES = {"minimal", "guided", "tutorial"}


def utc_now_iso() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat()


@dataclass
class SessionData:
    participant_id: str
    mode: str
    started_at: str
    events: List[Dict] = field(default_factory=list)
    commands_used: int = 0
    invalid_commands: int = 0
    tasks_completed: Set[str] = field(default_factory=set)
    current_space: str = "menu"


class UITestApp:
    def __init__(self, mode: str, participant_id: str, log_dir: str):
        self.mode = mode
        self.log_dir = log_dir
        self.session_id = f"{participant_id}_{mode}_{int(time.time())}"
        self.session = SessionData(
            participant_id=participant_id,
            mode=mode,
            started_at=utc_now_iso(),
        )
        self.running = True
        self.state = "menu"
        self.board_entities = ["Stone Golem"]
        self.technologies = ["Nano Shield", "Plasma Coil"]
        self.leaderboard = [("Ari", 1880), ("Mia", 1775), ("Noah", 1730)]
        self.tasks = [
            "enter_battle",
            "spectate_once",
            "open_collection",
            "open_ai_settings",
        ]

        self.handlers = {
            "menu": self._handle_menu,
            "battle": self._handle_battle,
            "cardcollection": self._handle_cardcollection,
            "ai_settings": self._handle_ai_settings,
        }

        self.guided_prompts = {
            "menu": [
                "battle",
                "cardcollection",
                "ai settings",
                "help",
                "quit",
            ],
            "battle": [
                "spectate battle",
                "play battle",
                "check leaderboard",
                "back",
            ],
            "cardcollection": [
                "list cards",
                "search card <name>",
                "back",
            ],
            "ai_settings": [
                "difficulty easy|normal|hard",
                "toggle hints",
                "back",
            ],
        }
        self.ai_difficulty = "normal"
        self.hints_enabled = True
        self.tutorial_active = mode == "tutorial"

    def run(self):
        self._print_header()
        self._log_event("session_start", {"space": self.state})

        while self.running:
            self.session.current_space = self.state
            if self.mode in {"guided", "tutorial"}:
                self._show_guidance()

            try:
                raw = input("> ").strip()
            except EOFError:
                self.running = False
                break
            if not raw:
                continue

            self.session.commands_used += 1
            self._log_event("command", {"space": self.state, "text": raw})
            handler = self.handlers[self.state]
            handler(raw)

        self._log_event("session_end", {"space": self.state})
        self._persist_logs()

    def _print_header(self):
        print("=" * 56)
        print("Usability Testing Lab - Terminal Prototype")
        print(f"Mode: {self.mode}")
        print("=" * 56)
        if self.mode == "minimal":
            print("Type commands. The system only confirms entered spaces.")
        elif self.mode == "guided":
            print("Type commands shown in each space.")
        else:
            print("A one-time tutorial will start now.")

        print("\nType 'quit' anytime to end session.\n")
        self._enter_space("menu")
        if self.mode == "tutorial":
            self._run_tutorial_sequence()

    def _show_tutorial(self):
        print("\nTutorial")
        print("- The game has two card types:")
        print("  1) Entity cards -> creatures you place on the board.")
        print("  2) Technology cards -> upgrades for entities on board.")
        print("- In this prototype, you navigate spaces using commands.")
        print("- Key spaces: menu, battle, cardcollection, ai settings.\n")

    def _wait_for_next(self):
        try:
            input("Press Enter to continue...")
        except EOFError:
            pass

    def _run_tutorial_sequence(self):
        if not self.tutorial_active:
            return

        self._log_event("tutorial_start", {"space": self.state})
        print("\n--- Tutorial Start ---")
        self._show_tutorial()
        self._wait_for_next()

        print("\nYou are in the main menu. From here you can enter:")
        print("- battle")
        print("- cardcollection")
        print("- ai settings")
        self._wait_for_next()

        self._enter_space("battle")
        print("In battle, you can:")
        print("- spectate battle")
        print("- play battle")
        print("- check leaderboard")
        print("Reminder: Entities are creatures; Technology cards buff entities.")
        self._wait_for_next()

        self._enter_space("cardcollection")
        print("Card collection lets you list and search cards.")
        self._wait_for_next()

        self._enter_space("ai_settings")
        print("AI settings lets you change difficulty and toggle hints.")
        self._wait_for_next()

        self._enter_space("menu")
        self.tutorial_active = False
        self._log_event("tutorial_end", {"space": self.state})
        print("--- Tutorial Complete ---")
        print("You are back in the main menu. Tutorial is now off for this session.\n")

    def _show_guidance(self):
        print(f"\n[{self.state}] commands:")
        for cmd in self.guided_prompts[self.state]:
            print(f"- {cmd}")

    def _enter_space(self, new_state: str):
        self.state = new_state
        self._log_event("space_entered", {"space": new_state})
        print(f"You entered: {new_state}")

        if new_state == "battle":
            self.session.tasks_completed.add("enter_battle")
        elif new_state == "cardcollection":
            self.session.tasks_completed.add("open_collection")
        elif new_state == "ai_settings":
            self.session.tasks_completed.add("open_ai_settings")

    def _handle_menu(self, command: str):
        cmd = command.lower()
        if cmd == "battle":
            self._enter_space("battle")
        elif cmd == "cardcollection":
            self._enter_space("cardcollection")
        elif cmd == "ai settings":
            self._enter_space("ai_settings")
        elif cmd == "help":
            print("Use the listed commands to move between spaces.")
        elif cmd == "quit":
            self.running = False
        else:
            self._invalid(command)

    def _handle_battle(self, command: str):
        cmd = command.lower()
        if cmd == "spectate battle":
            print("Spectating an AI battle...")
            self.session.tasks_completed.add("spectate_once")
            self._log_event("battle_spectate", {"result": "ok"})
        elif cmd == "play battle":
            entity = random.choice(self.board_entities)
            tech = random.choice(self.technologies)
            print(f"You play Entity: {entity}")
            print(f"You attach Technology: {tech}")
            self._log_event("battle_play", {"entity": entity, "tech": tech})
        elif cmd == "check leaderboard":
            print("Leaderboard")
            for name, rating in self.leaderboard:
                print(f"- {name}: {rating}")
            self._log_event("battle_leaderboard", {"rows": len(self.leaderboard)})
        elif cmd == "back":
            self._enter_space("menu")
        elif cmd == "quit":
            self.running = False
        else:
            self._invalid(command)

    def _handle_cardcollection(self, command: str):
        cmd = command.lower()
        if cmd == "list cards":
            print("Entities: Stone Golem, Ember Fox, Void Knight")
            print("Technologies: Nano Shield, Plasma Coil, Echo Servo")
            self._log_event("collection_list", {"result": "ok"})
        elif cmd.startswith("search card "):
            query = command[12:].strip()
            if query:
                print(f"Searched for card: {query}")
                self._log_event("collection_search", {"query": query})
            else:
                self._invalid(command)
        elif cmd == "back":
            self._enter_space("menu")
        elif cmd == "quit":
            self.running = False
        else:
            self._invalid(command)

    def _handle_ai_settings(self, command: str):
        cmd = command.lower()
        if cmd.startswith("difficulty "):
            value = cmd.split(" ", 1)[1].strip()
            if value in {"easy", "normal", "hard"}:
                self.ai_difficulty = value
                print(f"AI difficulty set to: {self.ai_difficulty}")
                self._log_event("ai_difficulty", {"value": self.ai_difficulty})
            else:
                self._invalid(command)
        elif cmd == "toggle hints":
            self.hints_enabled = not self.hints_enabled
            print(f"Hints enabled: {self.hints_enabled}")
            self._log_event("ai_toggle_hints", {"enabled": self.hints_enabled})
        elif cmd == "back":
            self._enter_space("menu")
        elif cmd == "quit":
            self.running = False
        else:
            self._invalid(command)

    def _invalid(self, command: str):
        self.session.invalid_commands += 1
        self._log_event("invalid_command", {"space": self.state, "text": command})
        print("Invalid command.")
        if self.mode in {"guided", "tutorial"}:
            print("Tip: use one of the shown commands.")

    def _log_event(self, event_type: str, payload: Dict):
        entry = {
            "timestamp_utc": utc_now_iso(),
            "event_type": event_type,
            "payload": payload,
            "space": self.state,
        }
        self.session.events.append(entry)

    def _persist_logs(self):
        os.makedirs(self.log_dir, exist_ok=True)
        ended_at = utc_now_iso()
        duration = len(self.session.events)
        completed = sorted(self.session.tasks_completed)

        summary = {
            "session_id": self.session_id,
            "participant_id": self.session.participant_id,
            "mode": self.session.mode,
            "started_at": self.session.started_at,
            "ended_at": ended_at,
            "commands_used": self.session.commands_used,
            "invalid_commands": self.session.invalid_commands,
            "tasks_target": self.tasks,
            "tasks_completed": completed,
            "task_completion_rate": round(len(completed) / len(self.tasks), 2),
            "event_count": duration,
        }

        json_path = os.path.join(self.log_dir, f"{self.session_id}.json")
        with open(json_path, "w", encoding="utf-8") as f:
            json.dump({"summary": summary, "events": self.session.events}, f, indent=2)

        csv_path = os.path.join(self.log_dir, "session_summary.csv")
        file_exists = os.path.exists(csv_path)
        with open(csv_path, "a", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=list(summary.keys()))
            if not file_exists:
                writer.writeheader()
            writer.writerow(summary)

        print("\nSession ended.")
        print(f"Saved JSON log: {json_path}")
        print(f"Updated summary CSV: {csv_path}")


def parse_args():
    parser = argparse.ArgumentParser(
        description="Terminal usability-testing micro app with three UI modes."
    )
    parser.add_argument(
        "--mode",
        required=True,
        choices=sorted(VALID_MODES),
        help="UI mode to run: minimal, guided, tutorial",
    )
    parser.add_argument(
        "--participant-id",
        required=True,
        help="Unique participant ID for log tracking (e.g., P01).",
    )
    parser.add_argument(
        "--log-dir",
        default="logs",
        help="Directory where session logs are stored.",
    )
    return parser.parse_args()


def main():
    args = parse_args()
    app = UITestApp(
        mode=args.mode,
        participant_id=args.participant_id,
        log_dir=args.log_dir,
    )
    app.run()


if __name__ == "__main__":
    main()
