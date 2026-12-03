import cv2
import numpy as np
import mss

# ================= НАСТРОЙКИ =================
BOARD_X = 458
BOARD_Y = 187
BOARD_SIZE = 594  
# ============================================

def show_crop():
    with mss.mss() as sct:
        monitor = {"top": BOARD_Y, "left": BOARD_X, "width": BOARD_SIZE, "height": BOARD_SIZE}
        img = np.array(sct.grab(monitor))
        # Конвертируем цвета
        img = cv2.cvtColor(img, cv2.COLOR_BGRA2BGR)
        
        # Рисуем сетку 8x8, чтобы ты видел, ровно ли нарезаются клетки
        step = BOARD_SIZE // 8
        for i in range(1, 8):
            cv2.line(img, (i*step, 0), (i*step, BOARD_SIZE), (0, 255, 0), 1)
            cv2.line(img, (0, i*step), (BOARD_SIZE, i*step), (0, 255, 0), 1)
            
        cv2.imshow("Calibration (Press ESC to quit)", img)

if __name__ == "__main__":
    print("Открываю окно калибровки. Нажми ESC чтобы закрыть.")
    while True:
        show_crop()
        if cv2.waitKey(100) == 27: # 27 - код клавиши Esc
            break
    cv2.destroyAllWindows()
