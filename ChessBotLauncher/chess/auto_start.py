import cv2
import numpy as np
import mss
import pyautogui
import tkinter as tk
import threading
import time
import random

class AutoClickNew1Min:
    def __init__(self, root):
        self.root = root
        self.root.title("Авто-кликер: Новая 1 мин.")
        self.root.geometry("330x230")
        self.root.attributes("-topmost", True)

        self.is_running = False
        self.clicks_count = 0
        self.custom_template = None

        tk.Label(root, text="Автопоиск кнопки «Новая 1 мин.»", font=("Arial", 10, "bold")).pack(pady=8)

        self.btn_start = tk.Button(root, text="▶ СТАРТ", command=self.start, bg="#28a745", fg="white", font=("Arial", 10, "bold"), width=18)
        self.btn_start.pack(pady=4)

        self.btn_stop = tk.Button(root, text="⏹ СТОП", command=self.stop, bg="#dc3545", fg="white", font=("Arial", 10, "bold"), width=18, state="disabled")
        self.btn_stop.pack(pady=4)

        self.btn_cap = tk.Button(root, text="🎯 Захватить кнопку с экрана", command=self.capture_button, bg="#007bff", fg="white", font=("Arial", 9), width=22)
        self.btn_cap.pack(pady=4)

        self.status_lbl = tk.Label(root, text="Ожидание запуска...", font=("Arial", 9), wraplength=300)
        self.status_lbl.pack(pady=8)

    def capture_button(self):
        self.status_lbl.config(text="Наведите курсор в ЦЕНТР кнопки «Новая 1 мин.» (3 сек)...", fg="blue")
        self.root.update()
        time.sleep(3)
        mx, my = pyautogui.position()
        with mss.mss() as sct:
            region = {"top": int(my - 18), "left": int(mx - 75), "width": 150, "height": 36}
            img = np.array(sct.grab(region))
            self.custom_template = cv2.cvtColor(img, cv2.COLOR_BGRA2BGR)
        self.status_lbl.config(text="Образец кнопки сохранён! Нажмите СТАРТ.", fg="green")

    def start(self):
        self.is_running = True
        self.btn_start.config(state="disabled")
        self.btn_stop.config(state="normal")
        self.status_lbl.config(text="Поиск кнопки...", fg="black")
        threading.Thread(target=self.scan_loop, daemon=True).start()

    def stop(self):
        self.is_running = False
        self.btn_start.config(state="normal")
        self.btn_stop.config(state="disabled")
        self.status_lbl.config(text="Остановлено", fg="black")

    def find_new_1min_button(self, screen_bgr):
        # 1. Если сохранён точный образец через кнопку захвата — ищем по нему
        if self.custom_template is not None:
            res = cv2.matchTemplate(screen_bgr, self.custom_template, cv2.TM_CCOEFF_NORMED)
            _, max_val, _, max_loc = cv2.minMaxLoc(res)
            if max_val >= 0.80:
                th, tw = self.custom_template.shape[:2]
                return (max_loc[0] + tw // 2, max_loc[1] + th // 2)
            return None

        # 2. Автопоиск тёмно-серой кнопки с белым текстом по центру
        gray = cv2.cvtColor(screen_bgr, cv2.COLOR_BGR2GRAY)
        btn_mask = cv2.inRange(gray, 35, 85)
        contours, _ = cv2.findContours(btn_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

        for cnt in contours:
            x, y, w, h = cv2.boundingRect(cnt)
            if 110 <= w <= 420 and 26 <= h <= 85 and 2.2 <= (w / float(h)) <= 7.5:
                roi_bgr = screen_bgr[y:y + h, x:x + w]
                b, g, r = cv2.split(roi_bgr)
                color_diff = np.mean(np.abs(r.astype(int) - g.astype(int))) + np.mean(np.abs(g.astype(int) - b.astype(int)))
                if color_diff > 14:
                    continue

                roi_gray = gray[y:y + h, x:x + w]
                center_roi = roi_gray[int(h * 0.18):int(h * 0.82), int(w * 0.12):int(w * 0.88)]
                left_edge = roi_gray[int(h * 0.2):int(h * 0.8), 2:max(6, int(w * 0.12))]
                right_edge = roi_gray[int(h * 0.2):int(h * 0.8), min(w - 6, int(w * 0.88)):w - 2]

                # По краям кнопки должен быть однородный тёмный фон без текста/иконок
                if np.max(left_edge) > 95 or np.max(right_edge) > 95:
                    continue

                white_pixels = np.sum(center_roi > 185)
                text_ratio = white_pixels / float(center_roi.size)
                if 0.05 <= text_ratio <= 0.35:
                    return (x + w // 2, y + h // 2)
        return None

    def scan_loop(self):
        with mss.mss() as sct:
            monitor = sct.monitors[0]
            while self.is_running:
                try:
                    screenshot = np.array(sct.grab(monitor))
                    screen_bgr = cv2.cvtColor(screenshot, cv2.COLOR_BGRA2BGR)

                    found = self.find_new_1min_button(screen_bgr)

                    if found:
                        px, py = found
                        cx = monitor["left"] + px + random.randint(-12, 12)
                        cy = monitor["top"] + py + random.randint(-4, 4)
                        pyautogui.moveTo(cx, cy, duration=0.15)
                        pyautogui.click()

                        self.clicks_count += 1
                        self.status_lbl.config(text=f"Нажато: «Новая 1 мин.» ({self.clicks_count})", fg="green")
                        time.sleep(2.5)
                    else:
                        self.status_lbl.config(text="Сканирование экрана...", fg="black")
                except Exception as e:
                    self.status_lbl.config(text=f"Ошибка: {e}", fg="red")

                time.sleep(0.7)

if __name__ == "__main__":
    root = tk.Tk()
    app = AutoClickNew1Min(root)
    root.mainloop()
