import tkinter as tk, threading, time, random, chess, logging, traceback, sys, os
from bot_core import ChessEngineWorker 

if len(sys.argv) < 2:
    print("=" * 50)
    print("❌ ОШИБКА: Бот должен запускаться только через Лаунчер!")
    print("=" * 50)
    input("Нажмите Enter для выхода...")
    sys.exit()

secret_token = sys.argv[1]
# Проверяем, совпадает ли ключ с тем, что передает лаунчер
if secret_token != "ne_meepo_secret_2026":
    print("=" * 50)
    print("❌ ОШИБКА: Неверный ключ авторизации!")
    print("=" * 50)
    input("Нажмите Enter для выхода...")
    sys.exit()

BG        = "#1c1c1c"
BG_CARD   = "#262626"
TITLE_BG  = "#0f0f0f"
BORDER    = "#333333"
ACCENT    = "#4caf50"
ACCENT_H  = "#66bb6a"
TEXT      = "#e0e0e0"
TEXT_DIM  = "#8a8a8a"
BTN_BG    = "#242424"
BTN_BG_H  = "#2e2e2e"
WIN_W, WIN_H = 360, 630

INITIAL_BOARD = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR"
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
LOG_PATH = os.path.join(BASE_DIR, "error.log")


class AnimatedToggle(tk.Canvas):
    def __init__(self, parent, variable, w=46, h=24, bg=BG, **kw):
        super().__init__(parent, width=w, height=h, bg=bg, highlightthickness=0, **kw)
        self.var = variable
        self.W, self.H = w, h
        self._pos = 1.0 if variable.get() else 0.0
        self._target = self._pos
        self._anim = False
        self.configure(cursor="hand2")
        self.bind("<Button-1>", self._toggle)
        variable.trace_add("write", lambda *_: self._on_var())
        self._draw()

    def _toggle(self, _=None): self.var.set(not self.var.get())
    def _on_var(self):
        self._target = 1.0 if self.var.get() else 0.0
        if not self._anim: self._animate()

    def _animate(self):
        self._anim = True
        d = self._target - self._pos
        if abs(d) < 0.03:
            self._pos = self._target; self._draw(); self._anim = False; return
        self._pos += d * 0.28; self._draw(); self.after(16, self._animate)

    def _lerp(self, c1, c2, t):
        r1, g1, b1 = self.winfo_rgb(c1); r2, g2, b2 = self.winfo_rgb(c2)
        r = int(r1 + (r2 - r1) * t) >> 8; g = int(g1 + (g2 - g1) * t) >> 8; b = int(b1 + (b2 - b1) * t) >> 8
        return f"#{r:02x}{g:02x}{b:02x}"

    def _draw(self):
        self.delete("all"); p = 2; r = (self.H - 2 * p) // 2
        track = self._lerp("#3a3a3a", ACCENT, self._pos)
        self.create_oval(p, p, p + 2 * r, self.H - p, fill=track, outline="")
        self.create_oval(self.W - p - 2 * r, p, self.W - p, self.H - p, fill=track, outline="")
        self.create_rectangle(p + r, p, self.W - p - r, self.H - p, fill=track, outline="")
        kr = r - 3; ky = self.H // 2; x1 = p + r + 1; x2 = self.W - p - r - 1
        kx = x1 + (x2 - x1) * self._pos
        self.create_oval(kx - kr, ky - kr, kx + kr, ky + kr, fill="#f0f0f0", outline="")


def bordered_button(parent, text, command, bg=BTN_BG, hover=BTN_BG_H, border=ACCENT, border_h=ACCENT_H, fg=TEXT, font=None):
    frame = tk.Frame(parent, bg=border)
    btn = tk.Button(frame, text=text, command=command, bg=bg, fg=fg, activebackground=hover, activeforeground=fg,
                    relief="flat", bd=0, highlightthickness=0, font=font or ("Segoe UI", 10, "bold"), cursor="hand2")
    def enter(_=None):
        frame.config(bg=border_h)
        if str(btn["state"]) != "disabled": btn.config(bg=hover)
    def leave(_=None):
        frame.config(bg=border); btn.config(bg=bg)
    btn.pack(fill="both", expand=True, padx=1, pady=1)
    for w in (frame, btn): w.bind("<Enter>", enter); w.bind("<Leave>", leave)
    return frame, btn


class SegmentedControl(tk.Frame):
    def __init__(self, parent, options, variable, bg=BG, btn_width=5):
        super().__init__(parent, bg=bg)
        self.var = variable; self.buttons = {}
        for label, value in options:
            f = tk.Frame(self, bg=BORDER)
            b = tk.Button(f, text=label, bd=0, relief="flat", highlightthickness=0, font=("Segoe UI", 9, "bold"),
                          cursor="hand2", width=btn_width, command=lambda v=value: self.var.set(v))
            b.pack(fill="both", expand=True, padx=1, pady=1); f.pack(side="left", padx=2)
            self.buttons[value] = (f, b)
        self.var.trace_add("write", lambda *_: self._update()); self._update()

    def _update(self):
        sel = self.var.get()
        for val, (f, b) in self.buttons.items():
            if val == sel: f.config(bg=ACCENT); b.config(bg=BG_CARD, fg=ACCENT)
            else: f.config(bg=BORDER); b.config(bg=BG, fg=TEXT_DIM)


class ChessAutoApp:
    def __init__(self, root):
        self.root = root
        self.root.overrideredirect(True); self.root.configure(bg=BG)
        self.root.geometry(f"{WIN_W}x{WIN_H}+120+80")
        self.root.update_idletasks(); self.root.attributes("-topmost", True); self.root.resizable(False, False)

        self.worker = ChessEngineWorker()
        self.is_running = False
        self.games = 0
        self.game_start_ts = time.time()
        self.game_over_count = 0
        self.last_board = None
        self.last_hint_board = None
        self.awaiting_opponent = False
        self.moves_count = 0
        self.tilt_counter = 0
        
        self.bot_last_move_ts = 0
        self.opponent_think_time = 0

        logging.basicConfig(filename=LOG_PATH, level=logging.ERROR, format="%(asctime)s %(levelname)s %(message)s", encoding="utf-8")
        self.log = logging.getLogger("chessbot")

        self._build_title_bar()
        self._build_body()

    def _build_title_bar(self):
        bar = tk.Frame(self.root, bg=TITLE_BG, height=38); bar.pack(fill="x", side="top"); bar.pack_propagate(False)
        tk.Frame(bar, bg=ACCENT, height=2).pack(side="bottom", fill="x")
        title = tk.Label(bar, text="♟  Chess Bot Auto-Player", bg=TITLE_BG, fg=TEXT, font=("Segoe UI", 10, "bold"), padx=14)
        title.pack(side="left", pady=9)
        
        close = tk.Button(bar, text="✕", command=self.root.destroy, bg=TITLE_BG, fg="#ef9a9a", relief="flat", bd=0,
                          font=("Segoe UI", 11, "bold"), width=3, cursor="hand2", activebackground="#5a1a1a", activeforeground="#ff8a80")
        close.pack(side="right", fill="y")
        close.bind("<Enter>", lambda e: close.config(bg="#5a1a1a")); close.bind("<Leave>", lambda e: close.config(bg=TITLE_BG))
        
        mini = tk.Button(bar, text="–", command=self._minimize, bg=TITLE_BG, fg=TEXT_DIM, relief="flat", bd=0,
                         font=("Segoe UI", 13, "bold"), width=3, cursor="hand2", activebackground=BG_CARD, activeforeground=TEXT)
        mini.pack(side="right", fill="y")
        mini.bind("<Enter>", lambda e: mini.config(bg=BG_CARD, fg=TEXT)); mini.bind("<Leave>", lambda e: mini.config(bg=TITLE_BG, fg=TEXT_DIM))
        
        for w in (bar, title): w.bind("<Button-1>", self._start_move); w.bind("<B1-Motion>", self._do_move)

    def _minimize(self):
        self._saved_geom = self.root.geometry(); self.root.overrideredirect(False); self.root.iconify()
        def restore(e=None):
            if self.root.state() == "normal":
                self.root.unbind("<Map>"); self.root.overrideredirect(True)
                if hasattr(self, "_saved_geom"): self.root.geometry(self._saved_geom)
                self.root.update_idletasks(); self.root.attributes("-topmost", True)
        self.root.bind("<Map>", restore)

    def _start_move(self, e):
        self._dx = e.x_root - self.root.winfo_x(); self._dy = e.y_root - self.root.winfo_y()

    def _do_move(self, e):
        self.root.geometry(f"+{e.x_root - self._dx}+{e.y_root - self._dy}")

    def _build_body(self):
        wrap = tk.Frame(self.root, bg=BORDER); wrap.pack(fill="both", expand=True)
        body = tk.Frame(wrap, bg=BG); body.pack(fill="both", expand=True, padx=1, pady=1)

        self.turn_var = tk.StringVar(value="auto")
        SegmentedControl(body, [("Авто", "auto"), ("Белые", "w"), ("Черные", "b")], self.turn_var).pack(pady=(10, 2))

        self.speed_var = tk.StringVar(value="med")
        SegmentedControl(body, [("Медл", "slow"), ("Сред", "med"), ("Быстр", "fast")], self.speed_var).pack(pady=2)

        self.auto_next = tk.BooleanVar(value=True)
        self._toggle_row(body, self.auto_next, "Автопоиск новой игры")

        self.human_sim = tk.BooleanVar(value=True)
        self._toggle_row(body, self.human_sim, "Имитация игрока")

        self.hint_mode = tk.BooleanVar(value=False)
        self._toggle_row(body, self.hint_mode, "Режим подсказки (Стрелка)")

        self.brilliant = tk.BooleanVar(value=False)
        self._toggle_row(body, self.brilliant, "Фарм бриллиантов")

        cal_btn_f, _ = bordered_button(body, "🎯 Запомнить кнопку «Реванш» (3с)", self.calibrate_btn, font=("Segoe UI", 8, "bold"))
        cal_btn_f.pack(pady=6, fill="x", padx=24)

        self.info_lbl = tk.Label(body, text="Цвет: Авто | Партий: 0", bg=BG, fg=TEXT, font=("Segoe UI", 9, "bold"))
        self.info_lbl.pack(pady=2)

        step_f, _ = bordered_button(body, "⚡ СДЕЛАТЬ ХОД", lambda: self.step(True)); step_f.pack(pady=2, fill="x", padx=24)
        start_f, self.btn_start = bordered_button(body, "▶ АВТО-РЕЖИМ", self.start); start_f.pack(pady=2, fill="x", padx=24)
        stop_f, self.btn_stop = bordered_button(body, "⏹ СТОП", self.stop); stop_f.pack(pady=2, fill="x", padx=24)
        self.btn_stop.config(state="disabled", fg=TEXT_DIM)

        self.status_lbl = tk.Label(body, text="Готов к работе", bg=BG, fg=TEXT_DIM, font=("Segoe UI", 9), wraplength=320, justify="center")
        self.status_lbl.pack(pady=6, padx=12)

    def _toggle_row(self, parent, variable, label):
        row = tk.Frame(parent, bg=BG); row.pack(pady=2)
        AnimatedToggle(row, variable).pack(side="left", padx=6)
        lbl = tk.Label(row, text=label, bg=BG, fg=TEXT, font=("Segoe UI", 9), cursor="hand2", width=24, anchor="w")
        lbl.pack(side="left"); lbl.bind("<Button-1>", lambda e: variable.set(not variable.get()))

    def calibrate_btn(self):
        self.status_lbl.config(text="Наведите мышь на ТЕКСТ кнопки (не на фон), ждите 3с...")
        self.root.update(); time.sleep(3)
        self.worker.capture_btn_template()
        self.status_lbl.config(text="Кнопка сохранена!")

    def _ui_call(self, func, timeout=10):
        if threading.current_thread() is threading.main_thread():
            try: return func()
            except Exception: self.log.exception("_ui_call упал"); return False
        result = [None]; done = threading.Event()
        def wrapper():
            try: result[0] = func()
            except Exception as e: result[0] = e; self.log.exception("wrapper упал")
            finally: done.set()
        self.root.after(0, wrapper); done.wait(timeout=timeout)
        return False if isinstance(result[0], Exception) else result[0]

    def _safe_click_new(self):
        def do_click():
            self.root.withdraw(); self.root.update_idletasks(); time.sleep(0.10)
            try: return self.worker.click_new_1min()
            finally:
                self.root.deiconify(); self.root.overrideredirect(True); self.root.attributes("-topmost", True)
        return bool(self._ui_call(do_click))

    def start(self):
        if not self.worker.templates or not self.worker.engine:
            self.status_lbl.config(text="Ошибка: проверь pieces и stockfish.exe!"); return
        self.is_running = True
        self.last_board = None; self.last_hint_board = None; self.awaiting_opponent = False; self.game_over_count = 0
        self.moves_count = 0; self.tilt_counter = 0; self.worker.locked_side = None
        self.game_start_ts = time.time(); self.bot_last_move_ts = time.time()
        self.btn_start.config(state="disabled", fg=TEXT_DIM); self.btn_stop.config(state="normal", fg=TEXT)
        threading.Thread(target=self.loop, daemon=True).start()

    def stop(self):
        self.is_running = False
        self.btn_start.config(state="normal", fg=TEXT); self.btn_stop.config(state="disabled", fg=TEXT_DIM)
        self.status_lbl.config(text="Остановлено")

    def step(self, force=False):
        if not self.worker.engine and not self.worker.init_stockfish(): return False
        try:
            fen, b_part, side = self.worker.scan_board(self.turn_var.get())
            self.info_lbl.config(text=f"Цвет: {'БЕЛЫЕ ♔' if side == 'w' else 'ЧЕРНЫЕ ♚'} | Партий: {self.games}")

            try:
                board = chess.Board(fen)
                if not board.is_valid(): self.game_over_count = 0; return False
                if board.is_game_over(): self.game_over_count += 1
                else: self.game_over_count = 0
            except Exception: self.game_over_count = 0; return False

            is_initial_new = False
            if b_part == INITIAL_BOARD:
                if self.last_board != INITIAL_BOARD:
                    self.game_start_ts = time.time(); self.moves_count = 0; self.tilt_counter = 0
                    self.last_board = INITIAL_BOARD; self.game_over_count = 0
                    self.awaiting_opponent = (side == "b")
                    if side == "b": return False
                    is_initial_new = True
                else: return False

            if not is_initial_new and not force and b_part == self.last_board: return False

            if not force and self.awaiting_opponent:
                time.sleep(0.15)
                _, b_part2, _ = self.worker.scan_board(self.turn_var.get())
                if b_part2 != b_part: return False
                try:
                    if not chess.Board(fen).is_valid(): return False
                except Exception: return False
                
                self.opponent_think_time = time.time() - self.bot_last_move_ts
                self.awaiting_opponent = False

            # Читаем реальный таймер
            real_time_left = self.worker.get_remaining_time()
            
            if real_time_left is not None:
                remaining_est = real_time_left
            else:
                elapsed = time.time() - self.game_start_ts
                remaining_est = max(3.0, 60.0 - elapsed * 0.55)

            panic = remaining_est < 15.0

            blunder_chance = 0.10 if self.human_sim.get() else 0.02
            if remaining_est < 15: blunder_chance += 0.15
            elif remaining_est < 30: blunder_chance += 0.05
            if self.tilt_counter > 0: blunder_chance += 0.15; self.tilt_counter -= 1

            t_engine_start = time.time()
            uci, tag = self.worker.get_move(
                fen, 
                human=self.human_sim.get(), 
                panic=panic, 
                blunder_chance=blunder_chance,
                brilliant=self.brilliant.get()
            )
            engine_think_time = time.time() - t_engine_start

            if uci:
                if self.hint_mode.get():
                    if b_part != self.last_hint_board:
                        self.worker.draw_arrow(uci, side)
                        self.last_hint_board = b_part
                        self.status_lbl.config(text=f"💡 Подсказка: {uci}")
                    return True

                # Динамическая задержка
                if not force and not panic:
                    if self.opponent_think_time < 1.5: delay = random.uniform(0.2, 0.6)
                    elif engine_think_time > 1.0: delay = random.uniform(1.0, 2.5)
                    else: delay = random.uniform(0.5, 1.5)
                    if tag == "blunder": delay += random.uniform(0.5, 1.0)
                    elif tag == "brilliant": delay += random.uniform(1.0, 2.0)
                    
                    start_delay = time.time()
                    while time.time() - start_delay < delay:
                        if not self.is_running: return False
                        time.sleep(0.1)
                        _, check_part, _ = self.worker.scan_board(self.turn_var.get())
                        if check_part != b_part:
                            self.last_board = check_part
                            self.awaiting_opponent = False
                            return True

                mode_tag = "⚡" if panic else ("💎" if tag == "brilliant" else ("🐟" if tag == "blunder" else ("?" if tag == "weird" else "")))
                time_str = f"{int(remaining_est//60)}:{int(remaining_est%60):02d}"
                self.status_lbl.config(text=f"[{'Ч' if side == 'b' else 'Б'}] {uci} {mode_tag} | ⏱ {time_str}")

                speed_mode = self.speed_var.get()
                drag_scale = 0.6 if panic else 1.0
                
                # fast=True ТОЛЬКО при панике, иначе всегда работает выбранный режим скорости
                self.worker.drag_piece(uci, side, speed_mode=speed_mode, fast=panic, duration_scale=drag_scale)

                time.sleep(0.15)
                _, after_part, _ = self.worker.scan_board(self.turn_var.get())
                if after_part == b_part:
                    time.sleep(0.15)
                    _, after_part, _ = self.worker.scan_board(self.turn_var.get())
                
                self.last_board = after_part
                self.awaiting_opponent = True
                self.moves_count += 1
                self.bot_last_move_ts = time.time()

                if tag == "blunder": self.tilt_counter = random.randint(1, 3)
                return True
        except Exception: self.log.exception("step() упал")
        return False

    def loop(self):
        idle = 0
        while self.is_running:
            try:
                if self.step(False):
                    idle = 0; time.sleep(0.2); continue
            except Exception: self.log.exception("loop/step")

            idle += 1
            if idle == 3 and self.game_over_count == 0: self.status_lbl.config(text="Ждём хода соперника...")
            elif idle == 15 and self.game_over_count == 0: self.status_lbl.config(text="Долгое ожидание...")

            confirmed_over = self.game_over_count >= 5
            long_stuck = idle >= 60

            if (long_stuck and self.moves_count == 0 and self.last_board not in (None, INITIAL_BOARD)):
                if idle == 60: self.status_lbl.config(text="⚠ Не вижу доску! Проверь калибровку.")
                time.sleep(0.35); continue

            if self.auto_next.get() and (confirmed_over or long_stuck):
                reason = "мат/пат" if confirmed_over else "таймаут"
                self.status_lbl.config(text=f"Партия окончена ({reason}). Новая...")

                clicked = False
                for _ in range(3):
                    if self._safe_click_new(): clicked = True; break
                    time.sleep(0.6)

                if clicked:
                    self.games += 1; self.last_board = None; self.awaiting_opponent = True
                    self.game_over_count = 0; self.moves_count = 0; self.tilt_counter = 0
                    self.game_start_ts = time.time(); self.bot_last_move_ts = time.time()
                    self.status_lbl.config(text="Старт новой партии..."); time.sleep(2.5); idle = 0
                else: self.status_lbl.config(text="Не вижу «Новая 1 мин.». Калибруй кнопку.")
            time.sleep(0.35)


if __name__ == "__main__":
    def _hook(exc_type, exc_value, exc_tb):
        with open(LOG_PATH, "a", encoding="utf-8") as f:
            f.write("\n=== CRASH ===\n"); traceback.print_exception(exc_type, exc_value, exc_tb, file=f)
        traceback.print_exception(exc_type, exc_value, exc_tb)

    sys.excepthook = _hook
    root = tk.Tk()
    try: app = ChessAutoApp(root)
    except Exception: _hook(*sys.exc_info()); root.destroy(); raise
    root.mainloop()
