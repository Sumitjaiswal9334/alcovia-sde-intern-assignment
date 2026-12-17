import json
from pathlib import Path
from threading import RLock
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"
LOG_PATH = ROOT / "actions_log.jsonl"
FILES = ("students", "parents", "coaches", "roadmaps", "sessions", "progress_logs", "faqs", "meta", "sample_calls")

class DataStore:
    def __init__(self, data_dir: Path = DATA_DIR, log_path: Path = LOG_PATH):
        self.data_dir, self.log_path = Path(data_dir), Path(log_path)
        self.lock = RLock()
        self.reload()

    def reload(self):
        self.data_dir.mkdir(parents=True, exist_ok=True)
        base = "https://raw.githubusercontent.com/gaurav-alcovia/sde-intern-take-home/main/data/"
        missing = [n for n in FILES if not (self.data_dir / f"{n}.json").exists()]
        if missing:
            from urllib.request import urlopen
            for n in missing:
                with urlopen(base + n + ".json", timeout=20) as response:
                    (self.data_dir / (n + ".json")).write_bytes(response.read())
        self.data = {n: json.loads((self.data_dir / (n + ".json")).read_text(encoding="utf-8")) for n in FILES}
        seed = self.data_dir / "sessions.original.json"
        if not seed.exists():
            seed.write_text(json.dumps(self.data["sessions"], indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        self.original = json.loads(json.dumps(self.data))
        self.original["sessions"] = json.loads(seed.read_text(encoding="utf-8"))

    def rows(self, name: str):
        return self.data[name]

    def save(self, name: str):
        (self.data_dir / f"{name}.json").write_text(json.dumps(self.data[name], indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    def append_action(self, action: dict):
        with self.lock:
            with self.log_path.open("a", encoding="utf-8") as f:
                f.write(json.dumps(action, ensure_ascii=False) + "\n")

    def actions(self):
        if not self.log_path.exists():
            return []
        out = []
        for line in self.log_path.read_text(encoding="utf-8").splitlines():
            try:
                if line.strip(): out.append(json.loads(line))
            except json.JSONDecodeError:
                continue
        return out

    def reset(self):
        with self.lock:
            self.data = json.loads(json.dumps(self.original))
            self.save("sessions")
            self.log_path.parent.mkdir(parents=True, exist_ok=True)
            self.log_path.write_text("", encoding="utf-8")
