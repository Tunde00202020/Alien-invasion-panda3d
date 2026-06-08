# Space Shooter 🚀

A 3D space shooter built with **Panda3D** — a Python-based 3D game engine.
No external assets needed — all geometry is generated in pure Python code.

## How to Run

### Step 1 — Install Python
Make sure you have Python 3.8+ installed: https://python.org

### Step 2 — Install Panda3D
```bash
pip install panda3d
```

### Step 3 — Run the game
```bash
python main.py
```

## Controls
| Key | Action |
|-----|--------|
| W / ↑ | Move up |
| S / ↓ | Move down |
| A / ← | Move left |
| D / → | Move right |
| Space | Shoot |
| Enter | Start / Restart |
| ESC | Quit |

## Gameplay
- Survive waves of asteroids and enemy ships
- Asteroids spin and fly toward you — shoot them before they hit
- Enemy ships advance then strafe, and shoot back at you
- Each wave adds more enemies and tougher asteroids
- You have 3 lives — flashing means you're invincible briefly after a hit
- Score multiplies by wave number

## Features
- Full 3D geometry built in Python — no model files needed
- Player ship banks when turning
- Enemy ships fire back and track your position
- Explosion particle system on every kill
- 400-star animated starfield background
- Wave announcement system
- Persistent best score during session

## Built With
- [Panda3D](https://www.panda3d.org/) — free, open-source Python 3D engine
- Pure Python — no external game assets
- Covers the Panda3D / MonoGame / PyGame engine bracket
