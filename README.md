## ASCII CLI Snake

A lightweight, dependency-free Snake game that runs in your terminal (Windows, macOS, Linux). Uses ASCII characters and non-blocking keyboard input. Works great in PowerShell, Command Prompt, or any Unix shell.

### Requirements
- Python 3.8+

### Run
```bash
python snake.py
```

Optional environment variables to change board size:
```bash
SNAKE_WIDTH=40 SNAKE_HEIGHT=22 python snake.py
```
On Windows PowerShell:
```powershell
$env:SNAKE_WIDTH=40; $env:SNAKE_HEIGHT=22; python .\snake.py
```

### Controls
- Arrow Keys or WASD to move
- Q to quit

### Notes
- The game uses simple ANSI escape sequences to render. If your terminal does not support ANSI, enable it or use a modern terminal (Windows 10+ terminals support this by default).



