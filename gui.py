
import sys
import random
import traceback
import subprocess
from pathlib import Path

import pygame

BASE_DIR = Path(__file__).resolve().parent
AI_EXE = BASE_DIR / "ai.exe"
STATE_PATH = BASE_DIR / "state.txt"
MOVE_PATH = BASE_DIR / "move.txt"
DIFFICULTY_PATH = BASE_DIR / "difficulty.txt"
PLAYER_BOARD_PATH = BASE_DIR / "player_board.txt"
AI_BOARD_PATH = BASE_DIR / "ai_board.txt"

WIDTH, HEIGHT = 1100, 720
GRID_SIZE = 10
CELL_SIZE = 40
MARGIN_X = 50
GRID_TOP = 120
GRID_BOTTOM = GRID_TOP + GRID_SIZE * CELL_SIZE

BG_COLOR = (30, 30, 50)
LINE_COLOR = (100, 150, 200)
TEXT_COLOR = (240, 240, 240)

HIT_COLOR = (220, 60, 60)
MISS_COLOR = (100, 100, 180)
SHIP_COLOR = (90, 130, 170)
HIGHLIGHT_OK = (70, 200, 120)
HIGHLIGHT_BAD = (230, 90, 90)

BUTTON_COLOR = (70, 120, 200)
BUTTON_HOVER_COLOR = (90, 140, 220)
BUTTON_TEXT_COLOR = (255, 255, 255)
WIN_COLOR = (255, 215, 0)
PANEL_BG = (20, 20, 35)
PANEL_BORDER = (120, 160, 210)

FLEET = [4, 3, 3, 2, 2, 2, 1, 1, 1, 1]

AI_DELAY_MS = 450
AI_CHAIN_DELAY_MS = 320

pygame.init()
font = pygame.font.SysFont("Arial", 24)
small_font = pygame.font.SysFont("Arial", 18)
mono_font = pygame.font.SysFont("Consolas", 18)
screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("Морський бій")
clock = pygame.time.Clock()


def empty_grid():
    return [['~' for _ in range(GRID_SIZE)] for _ in range(GRID_SIZE)]


def in_bounds(r: int, c: int) -> bool:
    return 0 <= r < GRID_SIZE and 0 <= c < GRID_SIZE


def can_place_ship(board, r, c, size, horizontal) -> bool:
    if horizontal:
        if c + size > GRID_SIZE:
            return False
    else:
        if r + size > GRID_SIZE:
            return False

    for i in range(size):
        rr = r + (0 if horizontal else i)
        cc = c + (i if horizontal else 0)
        if board[rr][cc] != '~':
            return False
        for dr in (-1, 0, 1):
            for dc in (-1, 0, 1):
                nr, nc = rr + dr, cc + dc
                if in_bounds(nr, nc) and board[nr][nc] == 'S':
                    return False
    return True


def place_ship(board, r, c, size, horizontal):
    coords = []
    for i in range(size):
        rr = r + (0 if horizontal else i)
        cc = c + (i if horizontal else 0)
        board[rr][cc] = 'S'
        coords.append((rr, cc))
    return coords


def generate_board_no_touch():
    board = empty_grid()
    for size in FLEET:
        placed = False
        for _ in range(5000):
            horizontal = random.choice([True, False])
            r = random.randint(0, GRID_SIZE - (1 if horizontal else size))
            c = random.randint(0, GRID_SIZE - (size if horizontal else 1))
            if can_place_ship(board, r, c, size, horizontal):
                place_ship(board, r, c, size, horizontal)
                placed = True
                break
        if not placed:
            return generate_board_no_touch()
    return board


def save_boards(player_board, ai_board):
    try:
        with open(PLAYER_BOARD_PATH, "w", encoding="utf-8") as f:
            for row in player_board:
                f.write(''.join(row) + "\n")
        with open(AI_BOARD_PATH, "w", encoding="utf-8") as f:
            for row in ai_board:
                f.write(''.join(row) + "\n")
    except Exception:
        traceback.print_exc()


def save_state_for_ai(player_board, shots_on_player, difficulty: str):
    with open(STATE_PATH, "w", encoding="utf-8") as f:
        for row in player_board:
            f.write(''.join(row) + "\n")
        f.write("\n")
        for row in shots_on_player:
            f.write(''.join(row) + "\n")
    DIFFICULTY_PATH.write_text(difficulty, encoding="utf-8")


def read_ai_move():
    try:
        data = MOVE_PATH.read_text(encoding="utf-8").strip()
        if not data or data == "-1 -1":
            return None
        r, c = map(int, data.split())
        if 0 <= r < GRID_SIZE and 0 <= c < GRID_SIZE:
            return (r, c)
        return None
    except Exception:
        return None


def count_shots(shots_grid):
    shots = 0
    hits = 0
    misses = 0
    for r in range(GRID_SIZE):
        for c in range(GRID_SIZE):
            v = shots_grid[r][c]
            if v in ('X', 'O'):
                shots += 1
            if v == 'X':
                hits += 1
            if v == 'O':
                misses += 1
    acc = (hits / shots * 100.0) if shots else 0.0
    return shots, hits, misses, acc


def ships_remaining(board, shots_grid):
    visited = [[False] * GRID_SIZE for _ in range(GRID_SIZE)]
    rem = {}

    for r in range(GRID_SIZE):
        for c in range(GRID_SIZE):
            if visited[r][c] or board[r][c] != 'S':
                continue

            stack = [(r, c)]
            visited[r][c] = True
            comp = []
            while stack:
                rr, cc = stack.pop()
                comp.append((rr, cc))
                for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    nr, nc = rr + dr, cc + dc
                    if in_bounds(nr, nc) and not visited[nr][nc] and board[nr][nc] == 'S':
                        visited[nr][nc] = True
                        stack.append((nr, nc))

            length = len(comp)
            sunk = all(shots_grid[rr][cc] == 'X' for rr, cc in comp)
            if not sunk:
                rem[length] = rem.get(length, 0) + 1

    return rem


def draw_text(lines, x, y, color=TEXT_COLOR, fnt=small_font, line_h=22):
    for i, line in enumerate(lines):
        surf = fnt.render(line, True, color)
        screen.blit(surf, (x, y + i * line_h))


def draw_button(rect: pygame.Rect, label: str, active=False):
    mouse = pygame.mouse.get_pos()
    hover = rect.collidepoint(mouse)
    col = BUTTON_HOVER_COLOR if hover else BUTTON_COLOR
    if active:
        col = (90, 170, 120)
    pygame.draw.rect(screen, col, rect, border_radius=6)
    pygame.draw.rect(screen, (20, 20, 30), rect, 2, border_radius=6)
    txt = small_font.render(label, True, BUTTON_TEXT_COLOR)
    screen.blit(txt, (rect.centerx - txt.get_width() // 2, rect.centery - txt.get_height() // 2))


def draw_grid(shots, offset_x, offset_y, title, show_ships=False, board=None, highlight=None, preview_cells=None, preview_ok=True):
    t = font.render(title, True, TEXT_COLOR)
    screen.blit(t, (offset_x + GRID_SIZE * CELL_SIZE // 2 - t.get_width() // 2, offset_y - 40))

    for r in range(GRID_SIZE):
        for c in range(GRID_SIZE):
            x = offset_x + c * CELL_SIZE
            y = offset_y + r * CELL_SIZE
            pygame.draw.rect(screen, (60, 60, 90), (x, y, CELL_SIZE, CELL_SIZE))
            pygame.draw.rect(screen, LINE_COLOR, (x, y, CELL_SIZE, CELL_SIZE), 1)

            if show_ships and board is not None and board[r][c] == 'S':
                pygame.draw.rect(screen, SHIP_COLOR, (x + 4, y + 4, CELL_SIZE - 8, CELL_SIZE - 8), border_radius=4)

            if shots[r][c] == 'X':
                pygame.draw.circle(screen, HIT_COLOR, (x + CELL_SIZE // 2, y + CELL_SIZE // 2), CELL_SIZE // 3)
            elif shots[r][c] == 'O':
                pygame.draw.circle(screen, MISS_COLOR, (x + CELL_SIZE // 2, y + CELL_SIZE // 2), CELL_SIZE // 4)

            if highlight is not None and highlight == (r, c):
                pygame.draw.rect(screen, (255, 255, 0), (x + 2, y + 2, CELL_SIZE - 4, CELL_SIZE - 4), 3)

    if preview_cells:
        col = HIGHLIGHT_OK if preview_ok else HIGHLIGHT_BAD
        for (r, c) in preview_cells:
            x = offset_x + c * CELL_SIZE
            y = offset_y + r * CELL_SIZE
            pygame.draw.rect(screen, col, (x + 2, y + 2, CELL_SIZE - 4, CELL_SIZE - 4), 3)


def cell_from_mouse(mx, my, offset_x, offset_y):
    if offset_x <= mx < offset_x + GRID_SIZE * CELL_SIZE and offset_y <= my < offset_y + GRID_SIZE * CELL_SIZE:
        c = (mx - offset_x) // CELL_SIZE
        r = (my - offset_y) // CELL_SIZE
        return int(r), int(c)
    return None


phase = "setup"
setup_mode = None

difficulty = "hard"

player_board = empty_grid()
ai_board = generate_board_no_touch()

shots_on_ai = empty_grid()
shots_on_player = empty_grid()

turn_owner = "player"

game_active = False
result_text = ""

player_turns = 0
ai_turns = 0

last_player_shot = None
last_ai_shot = None

ai_pending = False
ai_fire_at = 0

place_queue = FLEET.copy()
place_horizontal = True
placed_stack = []

stats_open = False


def start_battle():
    global phase, game_active, result_text
    global shots_on_ai, shots_on_player
    global turn_owner, player_turns, ai_turns
    global last_player_shot, last_ai_shot
    global ai_pending, ai_fire_at

    phase = "battle"
    game_active = True
    result_text = ""
    shots_on_ai = empty_grid()
    shots_on_player = empty_grid()

    turn_owner = "player"
    player_turns = 1
    ai_turns = 0

    last_player_shot = None
    last_ai_shot = None

    ai_pending = False
    ai_fire_at = 0

    save_boards(player_board, ai_board)


def reset_to_setup():
    global phase, setup_mode
    global player_board, ai_board
    global place_queue, place_horizontal, placed_stack
    global game_active, result_text
    global stats_open

    phase = "setup"
    setup_mode = None

    player_board = empty_grid()
    ai_board = generate_board_no_touch()

    place_queue = FLEET.copy()
    place_horizontal = True
    placed_stack = []

    game_active = False
    result_text = ""
    stats_open = False


def schedule_ai(delay_ms):
    global ai_pending, ai_fire_at
    ai_pending = True
    ai_fire_at = pygame.time.get_ticks() + delay_ms


def ai_take_one_shot():
    global last_ai_shot, result_text

    if not game_active:
        return None

    try:
        if not AI_EXE.exists():
            result_text = f"Не знайдено ai.exe у: {AI_EXE}"
            return None

        save_state_for_ai(player_board, shots_on_player, difficulty)

        res = subprocess.run(
            [str(AI_EXE), str(STATE_PATH), str(MOVE_PATH), difficulty],
            cwd=str(BASE_DIR),
            capture_output=True,
            text=True
        )
        if res.returncode != 0:
            result_text = "Помилка AI (див. консоль)"
            print("AI return code:", res.returncode)
            if res.stdout:
                print("AI stdout:\n", res.stdout)
            if res.stderr:
                print("AI stderr:\n", res.stderr)
            return None

        move = read_ai_move()
        if not move:
            return None

        r, c = move

        if shots_on_player[r][c] != '~':
            candidates = [(i, j) for i in range(GRID_SIZE) for j in range(GRID_SIZE) if shots_on_player[i][j] == '~']
            if not candidates:
                return None
            r, c = random.choice(candidates)

        last_ai_shot = (r, c)
        hit = (player_board[r][c] == 'S')
        shots_on_player[r][c] = 'X' if hit else 'O'
        return hit

    except Exception:
        result_text = "Не вдалося виконати хід AI (див. консоль)"
        traceback.print_exc()
        return None


def check_game_over():
    global game_active, result_text
    if all_ships_sunk(ai_board, shots_on_ai):
        game_active = False
        result_text = "Ви перемогли!"
    elif all_ships_sunk(player_board, shots_on_player):
        game_active = False
        result_text = "AI переміг!"


def all_ships_sunk(board, shots_grid):
    for r in range(GRID_SIZE):
        for c in range(GRID_SIZE):
            if board[r][c] == 'S' and shots_grid[r][c] != 'X':
                return False
    return True


def handle_player_shot(r, c):
    global last_player_shot
    if shots_on_ai[r][c] != '~':
        return None
    last_player_shot = (r, c)
    hit = (ai_board[r][c] == 'S')
    shots_on_ai[r][c] = 'X' if hit else 'O'
    return hit


BTN_EASY = pygame.Rect(WIDTH - 370, 15, 90, 32)
BTN_HARD = pygame.Rect(WIDTH - 270, 15, 90, 32)
BTN_NEW = pygame.Rect(WIDTH // 2 - 75, HEIGHT - 40, 150, 35)

BTN_SETUP_MANUAL = pygame.Rect((WIDTH - (2 * 220 + 30)) // 2, GRID_BOTTOM + 30, 220, 40)
BTN_SETUP_AUTO = pygame.Rect((WIDTH - (2 * 220 + 30)) // 2 + 220 + 30, GRID_BOTTOM + 30, 220, 40)

BTN_STATS = pygame.Rect(WIDTH - 170, 15, 140, 32)

LEFT_X = MARGIN_X
RIGHT_X = WIDTH - MARGIN_X - GRID_SIZE * CELL_SIZE

reset_to_setup()

while True:
    dt = clock.tick(60)
    screen.fill(BG_COLOR)

    if phase == "battle" and game_active and turn_owner == "ai" and ai_pending and pygame.time.get_ticks() >= ai_fire_at and not stats_open:
        ai_pending = False
        hit = ai_take_one_shot()
        if hit is None:
            turn_owner = "player"
            player_turns += 1
        else:
            check_game_over()
            if not game_active:
                pass
            elif hit:
                schedule_ai(AI_CHAIN_DELAY_MS)
            else:
                turn_owner = "player"
                player_turns += 1

    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            pygame.quit()
            sys.exit()

        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_TAB:
                stats_open = not stats_open
            if phase == "setup" and setup_mode == "manual":
                if event.key == pygame.K_r:
                    place_horizontal = not place_horizontal
                if event.key == pygame.K_BACKSPACE:
                    if placed_stack:
                        coords = placed_stack.pop()
                        for rr, cc in coords:
                            player_board[rr][cc] = '~'
                        place_queue.insert(0, len(coords))

            if event.key == pygame.K_ESCAPE and stats_open:
                stats_open = False

        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            mx, my = pygame.mouse.get_pos()

            if BTN_STATS.collidepoint(mx, my):
                stats_open = not stats_open
                continue

            if stats_open:
                continue

            if BTN_EASY.collidepoint(mx, my):
                difficulty = "easy"
                continue
            if BTN_HARD.collidepoint(mx, my):
                difficulty = "hard"
                continue
            if BTN_NEW.collidepoint(mx, my):
                reset_to_setup()
                continue

            if phase == "setup":
                if setup_mode is None:
                    if BTN_SETUP_MANUAL.collidepoint(mx, my):
                        setup_mode = "manual"
                        continue
                    if BTN_SETUP_AUTO.collidepoint(mx, my):
                        setup_mode = "auto"
                        player_board = generate_board_no_touch()
                        start_battle()
                        continue

                if setup_mode == "manual" and place_queue:
                    cell = cell_from_mouse(mx, my, RIGHT_X, GRID_TOP)
                    if cell:
                        r, c = cell
                        size = place_queue[0]
                        if can_place_ship(player_board, r, c, size, place_horizontal):
                            coords = place_ship(player_board, r, c, size, place_horizontal)
                            placed_stack.append(coords)
                            place_queue.pop(0)
                            if not place_queue:
                                start_battle()

            elif phase == "battle" and game_active and turn_owner == "player":
                if ai_pending:
                    continue
                cell = cell_from_mouse(mx, my, LEFT_X, GRID_TOP)
                if cell:
                    r, c = cell
                    res = handle_player_shot(r, c)
                    if res is None:
                        continue
                    check_game_over()
                    if not game_active:
                        continue
                    if not res:
                        turn_owner = "ai"
                        ai_turns += 1
                        schedule_ai(AI_DELAY_MS)

    hud_lines = []
    if phase == "setup":
        hud_lines.append("Розстановка кораблів")
        if setup_mode is None:
            hud_lines.append("Оберіть режим: ручна або автоматична")
        elif setup_mode == "manual":
            if place_queue:
                hud_lines.append(f"Поставте корабель: {place_queue[0]}-палубний   (R — повернути, Backspace — скасувати)")
            else:
                hud_lines.append("Готово")
        elif setup_mode == "auto":
            hud_lines.append("Автоматична розстановка…")
    else:
        who = "Ваш хід" if turn_owner == "player" else "Хід AI"
        hud_lines.append(f"{who}")

    draw_text(hud_lines, 20, 15, fnt=font, line_h=28)

    if not stats_open:
        if phase == "setup":
            draw_grid(empty_grid(), LEFT_X, GRID_TOP, "Поле AI", show_ships=False)
            draw_grid(empty_grid(), RIGHT_X, GRID_TOP, "Ваше поле (розстановка)", show_ships=True, board=player_board)

            if setup_mode is None:
                draw_button(BTN_SETUP_MANUAL, "Ручна розстановка")
                draw_button(BTN_SETUP_AUTO, "Авто розстановка")

        else:
            draw_grid(shots_on_ai, LEFT_X, GRID_TOP, "Поле AI", show_ships=False, highlight=last_player_shot)
            draw_grid(shots_on_player, RIGHT_X, GRID_TOP, "Ваша поле", show_ships=True, board=player_board, highlight=last_ai_shot)

            if not game_active:
                win_surface = font.render(result_text, True, WIN_COLOR)
                screen.blit(win_surface, (WIDTH // 2 - win_surface.get_width() // 2, HEIGHT // 2 - 20))

    else:
        panel = pygame.Rect(60, 70, WIDTH - 120, HEIGHT - 140)
        pygame.draw.rect(screen, PANEL_BG, panel, border_radius=14)
        pygame.draw.rect(screen, PANEL_BORDER, panel, 2, border_radius=14)

        title = font.render("Статистика", True, TEXT_COLOR)
        screen.blit(title, (panel.x + 20, panel.y + 15))

        p_shots, p_hits, p_miss, p_acc = count_shots(shots_on_ai)
        a_shots, a_hits, a_miss, a_acc = count_shots(shots_on_player)

        rem_ai = ships_remaining(ai_board, shots_on_ai)
        rem_pl = ships_remaining(player_board, shots_on_player)

        def fmt_rem(rem):
            parts = []
            for ln in sorted(rem.keys(), reverse=True):
                parts.append(f"{ln}×{rem[ln]}")
            return ", ".join(parts) if parts else "немає"

        left_block = [
            "ВИ",
            f"Ходи (черги): {player_turns}",
            f"Постріли: {p_shots}",
            f"Влучання: {p_hits}",
            f"Промахи: {p_miss}",
            f"Точність: {p_acc:.1f}%",
            "",
            "Кораблі, що залишились:",
            fmt_rem(rem_pl),
        ]

        right_block = [
            "AI",
            f"Ходи (черги): {ai_turns}",
            f"Постріли: {a_shots}",
            f"Влучання: {a_hits}",
            f"Промахи: {a_miss}",
            f"Точність: {a_acc:.1f}%",
            "",
            "Кораблі, що залишились:",
            fmt_rem(rem_ai),
        ]

        draw_text(left_block, panel.x + 30, panel.y + 70, fnt=mono_font, line_h=24)
        draw_text(right_block, panel.x + panel.w // 2 + 30, panel.y + 70, fnt=mono_font, line_h=24)

    draw_button(BTN_EASY, "Легкий", active=(difficulty == "easy"))
    draw_button(BTN_HARD, "Складний", active=(difficulty == "hard"))
    draw_button(BTN_NEW, "Нова гра")
    draw_button(BTN_STATS, "Статистика")

    if phase == "setup" and setup_mode == "manual" and place_queue and not stats_open:
        mx, my = pygame.mouse.get_pos()
        cell = cell_from_mouse(mx, my, RIGHT_X, GRID_TOP)
        if cell:
            r, c = cell
            size = place_queue[0]
            preview = []
            ok = can_place_ship(player_board, r, c, size, place_horizontal)
            for i in range(size):
                rr = r + (0 if place_horizontal else i)
                cc = c + (i if place_horizontal else 0)
                if in_bounds(rr, cc):
                    preview.append((rr, cc))
            draw_grid(empty_grid(), LEFT_X, GRID_TOP, "Поле AI")
            draw_grid(
                empty_grid(),
                RIGHT_X,
                GRID_TOP,
                "Ваше поле (розстановка)",
                show_ships=True,
                board=player_board,
                preview_cells=preview,
                preview_ok=ok
            )

    pygame.display.flip()
