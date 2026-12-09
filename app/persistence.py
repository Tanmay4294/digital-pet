import json
import os
import tempfile
from pathlib import Path
from typing import Any, Dict

ROOT = Path(os.environ.get('APPDATA', Path.home())) / 'CubePet'
ROOT.mkdir(parents=True, exist_ok=True)
PATH = ROOT / 'settings.json'

DEFAULT_SETTINGS: Dict[str, Any] = {
    'override_color_enabled': False,
    'override_color': '#20d6c7',
    'pet_size': 9,
    'keep_still': False,
    'speed': 48.0,
    'focus_timer_minutes': 25,
    'dnd': False,
    'autostart': False,
    'deadlines': [],
    'mood': 80.0,
    'hunger': 10.0,
    'energy': 80.0,
    'xp': 0,
    'level': 1,
    'reminders': {
        'break': True,
        'water': True,
        'eyes': True,
    },
    'game_allowlist': [
        'steam.exe',
        'valorant.exe',
        'minecraft.exe',
        'cs2.exe',
        'eldenring.exe',
        'cyberpunk2077.exe',
    ],
    'typing_monitoring': True,
    'music_monitoring': True,
    'coding_elapsed_seconds': 0.0,
    'edge_anchor_enabled': False,
}


def save(data: Dict[str, Any], path: Path = PATH) -> None:
    """Writes JSON atomically using a temporary file and os.replace."""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(dir=target.parent, suffix='.tmp')
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2)
        os.replace(name, target)
    finally:
        if os.path.exists(name):
            os.unlink(name)


def load(path: Path = PATH) -> Dict[str, Any]:
    """Loads JSON from disk, returning {} if missing or invalid."""
    try:
        return json.loads(Path(path).read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return {}


def load_settings(path: Path = PATH) -> Dict[str, Any]:
    """Loads settings merged with DEFAULT_SETTINGS."""
    merged = dict(DEFAULT_SETTINGS)
    merged['reminders'] = dict(DEFAULT_SETTINGS['reminders'])
    raw = load(path)
    if isinstance(raw, dict):
        for k, v in raw.items():
            if k == 'reminders' and isinstance(v, dict):
                merged['reminders'].update(v)
            else:
                merged[k] = v
    return merged
