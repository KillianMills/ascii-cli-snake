import os
import random
import sys
import time
from typing import List, Tuple, Optional


Position = Tuple[int, int]


class NonBlockingInput:
	"""Cross-platform non-blocking keyboard reader for arrows and WASD.

	Returns one of: "UP", "DOWN", "LEFT", "RIGHT", or None when no input.
	"""

	def __init__(self) -> None:
		self._platform = sys.platform
		self._stdin_fd: Optional[int] = None
		self._orig_term_settings = None
		self._use_windows = self._platform.startswith("win")
		if not self._use_windows:
			self._setup_unix()

	def _setup_unix(self) -> None:
		try:
			import termios
			import tty
			import fcntl
			import os as _os
			self._termios = termios
			self._tty = tty
			self._fcntl = fcntl
			self._os = _os
			selffd = sys.stdin.fileno()
			self._stdin_fd = selffd
			self._orig_term_settings = termios.tcgetattr(selffd)
			tty.setcbreak(selffd)
			flags = fcntl.fcntl(selffd, fcntl.F_GETFL)
			fcntl.fcntl(selffd, fcntl.F_SETFL, flags | os.O_NONBLOCK)
		except Exception:
			self._use_windows = True  # Fallback to Windows path which will no-op on Unix

	def restore(self) -> None:
		if not self._use_windows and self._stdin_fd is not None and self._orig_term_settings is not None:
			self._termios.tcsetattr(self._stdin_fd, self._termios.TCSADRAIN, self._orig_term_settings)

	def read(self) -> Optional[str]:
		if self._use_windows:
			try:
				import msvcrt
			except ImportError:
				return None
			if not msvcrt.kbhit():
				return None
			first = msvcrt.getch()
			# Arrow keys come in as a leading 0 or 224 (\xe0) followed by a code
			if first in (b"\x00", b"\xe0") and msvcrt.kbhit():
				code = msvcrt.getch()
				mapping = {72: "UP", 80: "DOWN", 75: "LEFT", 77: "RIGHT"}
				return mapping.get(code[0])
			# WASD
			key = first.decode(errors="ignore").lower()
			if key == "w":
				return "UP"
			if key == "s":
				return "DOWN"
			if key == "a":
				return "LEFT"
			if key == "d":
				return "RIGHT"
			return None
		else:
			try:
				data = sys.stdin.read(3)
			except Exception:
				return None
			if not data:
				return None
			# Arrow keys are ESC [ A/B/C/D
			if data.startswith("\x1b["):
				if data.endswith("A"):
					return "UP"
				if data.endswith("B"):
					return "DOWN"
				if data.endswith("C"):
					return "RIGHT"
				if data.endswith("D"):
					return "LEFT"
			# WASD
			k = data[-1].lower() if data else ""
			if k == "w":
				return "UP"
			if k == "s":
				return "DOWN"
			if k == "a":
				return "LEFT"
			if k == "d":
				return "RIGHT"
			return None


class SnakeGame:
	def __init__(self, width: int = 32, height: int = 18) -> None:
		# Playfield excludes the outer border that we draw; logical coords are inside [1..width-2], [1..height-2]
		self.width = max(10, width)
		self.height = max(8, height)
		self.score = 0
		start_x = self.width // 2
		start_y = self.height // 2
		self.snake: List[Position] = [(start_x, start_y), (start_x - 1, start_y), (start_x - 2, start_y)]
		self.direction: Position = (1, 0)  # moving right initially
		self.pending_direction: Optional[Position] = None
		self.food: Position = self._spawn_food()
		self.game_over = False

	def _spawn_food(self) -> Position:
		while True:
			x = random.randint(1, self.width - 2)
			y = random.randint(1, self.height - 2)
			pos = (x, y)
			if pos not in self.snake:
				return pos

	def _set_direction_from_input(self, key: Optional[str]) -> None:
		if key is None:
			return
		mapping = {
			"UP": (0, -1),
			"DOWN": (0, 1),
			"LEFT": (-1, 0),
			"RIGHT": (1, 0),
		}
		new_dir = mapping.get(key)
		if new_dir is None:
			return
		# Prevent reversing directly into itself
		if (new_dir[0] == -self.direction[0] and new_dir[1] == -self.direction[1]):
			return
		self.pending_direction = new_dir

	def _advance(self) -> None:
		if self.pending_direction is not None:
			self.direction = self.pending_direction
			self.pending_direction = None
		head_x, head_y = self.snake[0]
		dx, dy = self.direction
		new_head = (head_x + dx, head_y + dy)
		# Check wall collision (include borders at 0 and width-1/height-1)
		if new_head[0] <= 0 or new_head[0] >= self.width - 1 or new_head[1] <= 0 or new_head[1] >= self.height - 1:
			self.game_over = True
			return
		# Check self collision
		if new_head in self.snake:
			self.game_over = True
			return
		self.snake.insert(0, new_head)
		if new_head == self.food:
			self.score += 1
			self.food = self._spawn_food()
		else:
			self.snake.pop()

	def _render(self) -> None:
		# Clear screen and move cursor to home
		sys.stdout.write("\x1b[2J\x1b[H")
		border_horizontal = "#" * self.width
		lines: List[str] = [border_horizontal]
		# Build inner rows
		snake_set = set(self.snake)
		for y in range(1, self.height - 1):
			row_chars = ["#"]
			for x in range(1, self.width - 1):
				pos = (x, y)
				if pos == self.snake[0]:
					row_chars.append("@")  # head
				elif pos in snake_set:
					row_chars.append("o")
				elif pos == self.food:
					row_chars.append("*")
				else:
					row_chars.append(" ")
			row_chars.append("#")
			lines.append("".join(row_chars))
		lines.append(border_horizontal)
		# HUD
		lines.append(f"Score: {self.score}    Controls: Arrows or WASD, Q to quit")
		sys.stdout.write("\n".join(lines))
		sys.stdout.flush()

	def run(self) -> None:
		reader = NonBlockingInput()
		try:
			last_tick = 0.0
			seconds_per_tick = 0.10  # 10 FPS
			while not self.game_over:
				# Input
				key = reader.read()
				if key is not None:
					self._set_direction_from_input(key)
				# Quick exit on 'q'
				if not reader._use_windows:
					# On unix path, check raw char as well
					pass
				# Tick pacing
				now = time.perf_counter()
				if now - last_tick >= seconds_per_tick:
					last_tick = now
					self._advance()
					self._render()
				# Check for 'q' pressed cross-platform (best-effort)
				if _key_quit_pressed():
					self.game_over = True
					break
				time.sleep(0.005)
		finally:
			reader.restore()
			self._render_game_over()

	def _render_game_over(self) -> None:
		sys.stdout.write("\x1b[2J\x1b[H")
		msg = [
			"#######################",
			"      GAME  OVER       ",
			f"       SCORE: {self.score:>3}     ",
			"",
			"   Thanks for playing!  ",
		]
		sys.stdout.write("\n".join(msg) + "\n")
		sys.stdout.flush()


def _key_quit_pressed() -> bool:
	# Best-effort immediate quit detection for both Windows and Unix
	if sys.platform.startswith("win"):
		try:
			import msvcrt
			if msvcrt.kbhit():
				ch = msvcrt.getch()
				if ch in (b"q", b"Q"):
					return True
		except Exception:
			return False
		return False
	else:
		try:
			import select
			if sys.stdin in select.select([sys.stdin], [], [], 0)[0]:
				ch = sys.stdin.read(1)
				return ch.lower() == "q"
		except Exception:
			return False
		return False


def main() -> None:
	# Allow overriding size via environment variables for convenience
	try:
		width = int(os.environ.get("SNAKE_WIDTH", "32"))
		height = int(os.environ.get("SNAKE_HEIGHT", "18"))
	except ValueError:
		width, height = 32, 18
	game = SnakeGame(width=width, height=height)
	game.run()


if __name__ == "__main__":
	main()



