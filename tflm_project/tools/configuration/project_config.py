"""Load the repository Phase 1 configuration without duplicating constants."""
from pathlib import Path
import yaml

ROOT = Path(__file__).resolve().parents[3]
CONFIG_PATH = ROOT / "config" / "project.yaml"
PROJECT_CONFIG = yaml.safe_load(CONFIG_PATH.read_text())


def configured_value(section: str, key: str):
    entry = PROJECT_CONFIG[section][key]
    return entry["value"] if isinstance(entry, dict) else entry
