import cv2, numpy as np, mss, chess, os, time, pyautogui, random
from stockfish import Stockfish
import pytesseract
from PIL import Image

# Отключаем встроенные задержки pyautogui (ускоряет работу)
pyautogui.PAUSE = 0

pytesseract.pytesseract.tesseract_cmd = r'C:\Program Files\Tesseract-OCR\tesseract.exe'

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
STOCKFISH_PATH = os.path.join(BASE_DIR, "stockfish.exe")
PIECES_DIR = os.path.join(BASE_DIR, "pieces")
BTN_TPL_PATH = os.path.join(BASE_DIR, "new_1min_btn.png")

BOARD_X = 501
BOARD_Y = 185
BOARD_SIZE = 552
SQUARE_SIZE = BOARD_SIZE // 8

class ChessEngineWorker:
    def __init__(self):
        self.engine = None
        self.locked_side = None
        self.templates = self.load_templates()
        self.btn_tpl = cv2.imread(BTN_TPL_PATH) if os.path.exists(BTN_TPL_PATH) else None
        
        # Автоматическое определение области таймера (справа снизу от доски)
        self.timer_region = {
            "top": BOARD_Y + BOARD_SIZE + 5, 
            "left": BOARD_X + BOARD_SIZE - 130, 
            "width": 130, 
            "height": 45
        }
        
        self.init_stockfish()

    def init_stockfish(self):
        try:
            self.engine = Stockfish(path=STOCKFISH_PATH, depth=12)
            self.engine.set_skill_level(20)
            return True
        except Exception:
            self.engine = None
            return False

    def load_templates(self):
        templates = []
        mapping = {'wp':'P','wn':'N','wb':'B','wr':'R','wq':'Q','wk':'K',
                   'bp':'p','bn':'n','bb':'b','br':'r','bq':'q','bk':'k'}
        bgs = (np.array((181, 217, 240), dtype=np.float32),
               np.array((99, 136, 181), dtype=np.float32))
               
        for p, ch in mapping.items():
            path = os.path.join(PIECES_DIR, f"{p}.png")
            if not os.path.exists(path):
                path = os.path.join(PIECES_DIR, f"{p}{p.upper()}.png")
            if os.path.exists(path):
                img = cv2.imread(path, cv2.IMREAD_UNCHANGED)
                if img is None: continue
                img = cv2.resize(img, (SQUARE_SIZE, SQUARE_SIZE))
                if img.ndim == 3 and img.shape[-1] == 4:
                    a = (img[:, :, 3] / 255.0)[:, :, None]
                    bgr = img[:, :, :3].astype(np.float32)
                    for bg in bgs:
                        g = cv2.cvtColor((bgr * a + bg * (1.0 - a)).astype(np.uint8), cv2.COLOR_BGR2GRAY)
                        templates.append((ch, g[6:-6, 6:-6]))
                else:
                    g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY) if img.ndim == 3 else img
                    templates.append((ch, g[6:-6, 6:-6]))
        return templates

    def capture_btn_template(self):
        mx, my = pyautogui.position()
        w, h = 200, 50
        try:
            with mss.mss() as sct:
                img = np.array(sct.grab({"top": int(my - h//2), "left": int(mx - w//2), "width": w, "height": h}))
                self.btn_tpl = cv2.cvtColor(img, cv2.COLOR_BGRA2BGR)
                cv2.imwrite(BTN_TPL_PATH, self.btn_tpl)
        except Exception:
            img = pyautogui.screenshot(region=(int(mx - w//2), int(my - h//2), w, h))
            self.btn_tpl = cv2.cvtColor(np.array(img), cv2.COLOR_RGB2BGR)
            cv2.imwrite(BTN_TPL_PATH, self.btn_tpl)

    def _safe_grab(self, region):
        try:
            with mss.mss() as sct:
                img = np.array(sct.grab(region))
                return cv2.cvtColor(img, cv2.COLOR_BGRA2BGR)
        except Exception:
            try:
                img = pyautogui.screenshot(region=(region["left"], region["top"], region["width"], region["height"]))
                return cv2.cvtColor(np.array(img), cv2.COLOR_RGB2BGR)
            except Exception as e:
                return np.zeros((region["height"], region["width"], 3), dtype=np.uint8)

    def get_remaining_time(self):
        try:
            img = self._safe_grab(self.timer_region)
            gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
            _, thresh = cv2.threshold(gray, 150, 255, cv2.THRESH_BINARY_INV)
            text = pytesseract.image_to_string(thresh, config='--psm 7').strip()
            
            if ':' in text:
                parts = text.split(':')
                mins = int(''.join(filter(str.isdigit, parts[0])))
                secs = int(''.join(filter(str.isdigit, parts[1][:2])))
                return mins * 60 + secs
        except Exception:
            pass
        return None

    def scan_board(self, mode="auto"):
        # Проверяем, находится ли курсор над доской. Если да — уводим его влево, чтобы убрать подсветку клетки от Lichess
        mx, my = pyautogui.position()
        if (BOARD_X <= mx <= BOARD_X + BOARD_SIZE) and (BOARD_Y <= my <= BOARD_Y + BOARD_SIZE):
            pyautogui.moveTo(BOARD_X - 150, BOARD_Y)
            time.sleep(0.05) 

        region = {"top": BOARD_Y, "left": BOARD_X, "width": BOARD_SIZE, "height": BOARD_SIZE}
        img_bgr = self._safe_grab(region)
        gray = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2GRAY)

        raw = [[None] * 8 for _ in range(8)]
        for r in range(8):
            for c in range(8):
                sq = gray[r*SQUARE_SIZE:(r+1)*SQUARE_SIZE, c*SQUARE_SIZE:(c+1)*SQUARE_SIZE]
                if np.std(sq[18:-18, 18:-18]) < 5.5: continue
                best_ch, best_sc = None, 0.55
                for ch, tpl in self.templates:
                    _, val, _, _ = cv2.minMaxLoc(cv2.matchTemplate(sq, tpl, cv2.TM_CCOEFF_NORMED))
                    if val > best_sc:
                        best_sc, best_ch = val, ch
                if best_ch: raw[r][c] = best_ch

        side = self.detect_side(raw, mode)
        is_b = (side == "b")
        fmat = [[None] * 8 for _ in range(8)]
        for r in range(8):
            for c in range(8):
                if raw[r][c]: fmat[7-r if is_b else r][7-c if is_b else c] = raw[r][c]

        rows = []
        for r in range(8):
            emp, s = 0, ""
            for c in range(8):
                if fmat[r][c] is None: emp += 1
                else:
                    if emp: s += str(emp); emp = 0
                    s += fmat[r][c]
            if emp: s += str(emp)
            rows.append(s)
        b_part = "/".join(rows)
        return f"{b_part} {side} - - 0 1", b_part, side

    def detect_side(self, mat, mode):
        if mode in ("w", "b"):
            self.locked_side = mode
            return mode
        bot_w = sum(1 for r in (6, 7) for c in range(8) if mat[r][c] and mat[r][c].isupper())
        bot_b = sum(1 for r in (6, 7) for c in range(8) if mat[r][c] and mat[r][c].islower())
        top_w = sum(1 for r in (0, 1) for c in range(8) if mat[r][c] and mat[r][c].isupper())
        top_b = sum(1 for r in (0, 1) for c in range(8) if mat[r][c] and mat[r][c].islower())

        if bot_w >= 8 and top_b >= 8: self.locked_side = "w"
        elif bot_b >= 8 and top_w >= 8: self.locked_side = "b"
        elif self.locked_side is None:
            wk = [r for r in range(8) for c in range(8) if mat[r][c] == 'K']
            bk = [r for r in range(8) for c in range(8) if mat[r][c] == 'k']
            if wk and bk: self.locked_side = "w" if wk[0] > bk[0] else "b"
        return self.locked_side or "w"

    def get_move(self, fen, human=True, panic=False, blunder_chance=0.0, brilliant=False):
        try:
            board = chess.Board(fen)
            piece_count = len(board.piece_map())
        except:
            piece_count = 32

        if panic:
            depth = 6
        elif piece_count < 10:
            depth = 15 + random.randint(-1, 2)
        elif piece_count < 20:
            depth = 12 + random.randint(-1, 2)
        else:
            depth = 9 + random.randint(-1, 2)

        self.engine.set_depth(depth)
        self.engine.set_fen_position(fen, False)

        if human and not panic:
            if random.random() < blunder_chance:
                top = self.engine.get_top_moves(3)
                if len(top) >= 2: return top[1]["Move"], "weird"

        if brilliant:
            top_moves = self.engine.get_top_moves(5)
            b = chess.Board(fen)
            for move_info in top_moves:
                m = chess.Move.from_uci(move_info["Move"])
                if b.is_capture(m): continue
                
                b.push(m)
                if b.is_attacked_by(b.turn, m.to_square):
                    eval_score = move_info.get("Centipawn")
                    if eval_score is None: eval_score = 0
                    if eval_score > -50:
                        return move_info["Move"], "brilliant"
                b.pop()

        return self.engine.get_best_move(), None

    def draw_arrow(self, uci, side):
        import tkinter as tk
        move = chess.Move.from_uci(uci)
        is_b = (side == "b")

        def coords(sq):
            f, r = chess.square_file(sq), chess.square_rank(sq)
            return (BOARD_X + ((7-f) if is_b else f) * SQUARE_SIZE + SQUARE_SIZE/2,
                    BOARD_Y + (r if is_b else (7-r)) * SQUARE_SIZE + SQUARE_SIZE/2)

        sx, sy = coords(move.from_square)
        ex, ey = coords(move.to_square)

        root = tk.Toplevel()
        root.overrideredirect(True)
        root.attributes('-topmost', True)
        root.attributes('-alpha', 0.8)
        root.attributes('-transparentcolor', 'black')
        root.config(bg='black')
        root.geometry(f"{root.winfo_screenwidth()}x{root.winfo_screenheight()}+0+0")
        
        canvas = tk.Canvas(root, bg='black', highlightthickness=0)
        canvas.pack(fill='both', expand=True)
        canvas.create_line(sx, sy, ex, ey, arrow=tk.LAST, fill='#00FF00', width=8, arrowshape=(16, 20, 8))
        root.after(2500, root.destroy)

    def drag_piece(self, uci, side, speed_mode="med", fast=False, duration_scale=1.0):
        move = chess.Move.from_uci(uci)
        is_b = (side == "b")

        def coords(sq):
            f, r = chess.square_file(sq), chess.square_rank(sq)
            return (BOARD_X + ((7-f) if is_b else f) * SQUARE_SIZE + SQUARE_SIZE/2,
                    BOARD_Y + (r if is_b else (7-r)) * SQUARE_SIZE + SQUARE_SIZE/2)

        sx, sy = coords(move.from_square)
        ex, ey = coords(move.to_square)
        sx += random.uniform(-2, 2); sy += random.uniform(-2, 2)
        ex += random.uniform(-2, 2); ey += random.uniform(-2, 2)

        mid_x, mid_y = (sx + ex) / 2, (sy + ey) / 2
        dx, dy = ex - sx, ey - sy
        dist = (dx**2 + dy**2)**0.5
        
        if dist > 0:
            nx, ny = -dy / dist, dx / dist
            offset = random.uniform(20, 40) * random.choice([-1, 1])
            ctrl_x, ctrl_y = mid_x + nx * offset, mid_y + ny * offset
        else:
            ctrl_x, ctrl_y = mid_x, mid_y

        # Подводим мышь к фигуре
        pyautogui.moveTo(sx, sy)
        time.sleep(0.05) # Даем время Lichess подсветить фигуру
        
        # Зажимаем
        pyautogui.mouseDown()
        time.sleep(0.08) # Даем время Lichess зарегистрировать захват

        # Первое микродвижение (10 пикселей), чтобы Lichess точно понял, что мы тащим, а не кликаем
        if dist > 0:
            pyautogui.moveTo(sx + (dx/dist)*10, sy + (dy/dist)*10)
            time.sleep(0.02)

        # Настройка реальных скоростей
        if fast:
            base_dur = 0.05
            steps = 6
        else:
            if speed_mode == "fast":
                base_dur = 0.2
                steps = 10
            elif speed_mode == "slow":
                base_dur = 1.0
                steps = 30
            else: # med
                base_dur = 0.5
                steps = 20

        step_sleep = base_dur / steps
        for i in range(1, steps + 1):
            t = i / steps
            t_ease = t * t * (3.0 - 2.0 * t)
            x = (1-t_ease)**2 * sx + 2*(1-t_ease)*t_ease * ctrl_x + t_ease**2 * ex
            y = (1-t_ease)**2 * sy + 2*(1-t_ease)*t_ease * ctrl_y + t_ease**2 * ey
            pyautogui.moveTo(x, y)
            time.sleep(step_sleep)

        # Плавно отпускаем
        pyautogui.mouseUp()

        if move.promotion:
            time.sleep(0.2)
            offs = {chess.QUEEN: 0, chess.KNIGHT: 1, chess.ROOK: 2, chess.BISHOP: 3}
            pyautogui.click(ex, ey + offs.get(move.promotion, 0) * SQUARE_SIZE)

    def click_new_1min(self):
        region = {"top": 0, "left": 0, "width": pyautogui.size()[0], "height": pyautogui.size()[1]}
        scr = self._safe_grab(region)

        if self.btn_tpl is not None:
            res = cv2.matchTemplate(scr, self.btn_tpl, cv2.TM_CCOEFF_NORMED)
            _, val, _, loc = cv2.minMaxLoc(res)
            if val >= 0.70: 
                th, tw = self.btn_tpl.shape[:2]
                pyautogui.click(loc[0] + tw // 2, loc[1] + th // 2)
                self.locked_side = None
                return True

        gray = cv2.cvtColor(scr, cv2.COLOR_BGR2GRAY)
        contours, _ = cv2.findContours(cv2.inRange(gray, 30, 90), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        for cnt in contours:
            x, y, w, h = cv2.boundingRect(cnt)
            if 100 <= w <= 420 and 24 <= h <= 85 and 2.0 <= (w / float(h)) <= 8.0:
                roi = gray[y:y+h, x:x+w]
                center = roi[int(h*0.18):int(h*0.82), int(w*0.12):int(w*0.88)]
                if 0.04 <= (np.sum(center > 175) / float(center.size)) <= 0.38:
                    pyautogui.click(x + w // 2, y + h // 2)
                    self.locked_side = None
                    return True
        return False
