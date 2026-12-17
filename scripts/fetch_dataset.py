"""Fetch the public synthetic assignment dataset."""
from pathlib import Path
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
BASE = "https://raw.githubusercontent.com/gaurav-alcovia/sde-intern-take-home/main/data/"
FILES = ["students.json", "parents.json", "coaches.json", "roadmaps.json", "sessions.json", "progress_logs.json", "faqs.json", "meta.json", "sample_calls.json"]

def main():
    DATA.mkdir(parents=True, exist_ok=True)
    for name in FILES:
        target = DATA / name
        if target.exists() and target.stat().st_size:
            continue
        with urlopen(BASE + name, timeout=20) as response:
            target.write_bytes(response.read())
        print(f"Downloaded data/{name}")

if __name__ == "__main__":
    main()
