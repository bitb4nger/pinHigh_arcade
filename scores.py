# scores.py — Persistent high score storage for PinHigh Arcade
# Saves to hiscores.txt on the Pico's flash filesystem.
# Format: one "GAME:score" per line, e.g. "SNAKE:42"

_FILE = 'hiscores.txt'

def _load():
    data = {}
    try:
        with open(_FILE, 'r') as f:
            for line in f:
                line = line.strip()
                if ':' in line:
                    k, v = line.split(':', 1)
                    try:
                        data[k.strip()] = int(v.strip())
                    except:
                        pass
    except:
        pass
    return data

def get(game):
    """Return the saved high score for a game, or 0 if none."""
    return _load().get(game, 0)

def save(game, score):
    """Save score for game if it beats the current record."""
    data = _load()
    if score > data.get(game, 0):
        data[game] = score
        try:
            with open(_FILE, 'w') as f:
                for k, v in data.items():
                    f.write('{}:{}\n'.format(k, v))
        except:
            pass
