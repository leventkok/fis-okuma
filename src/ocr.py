

import sys
from pathlib import Path

import cv2 
import numpy as np
import matplotlib.pyplot as plt
import pytesseract


from scanner import goruntu_oku, fisi_tara

TESSERACT_YOLU = Path(r"C:\Program Files\Tesseract-OCR\tesseract.exe")

if TESSERACT_YOLU.exists():
    pytesseract.pytesseract.tesseract_cmd = str(TESSERACT_YOLU)

def gri_seviye(bgr):
    return cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)

def golge_temizle(bgr):
    gri = gri_seviye(bgr)

    kernel = np.ones((25, 25), np.uint8)
    arka_plan = cv2.morphologyEx(gri, cv2.MORPH_CLOSE, kernel)

    temiz = cv2.divide(gri, arka_plan, scale=255)

    return cv2.normalize(temiz, None, 0, 255, cv2.NORM_MINMAX)


def adaptive_esikle(bgr):
    gri = gri_seviye(bgr)
    return cv2.adaptiveThreshold(gri, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, blockSize = 51, C=15)


def cizgileri_sil(bgr):
    gri = gri_seviye(bgr)
    ters = cv2.adaptiveThreshold(gri, 255, cv2.ADAPTIVE_THRESH_MEAN_C,                                 cv2.THRESH_BINARY_INV, 25, 15)
    yukseklik, genislik = gri.shape
    yatay_kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (genislik // 25, 1))
    dikey_kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (1, yukseklik // 25))
    yatay = cv2.morphologyEx(ters, cv2.MORPH_OPEN, yatay_kernel)
    dikey = cv2.morphologyEx(ters, cv2.MORPH_OPEN, dikey_kernel)
    cizgiler = cv2.dilate(cv2.bitwise_or(yatay, dikey), np.ones((3, 3), np.uint8))
    temiz = gri.copy()
    temiz[cizgiler > 0] = 255
    return temiz


ON_ISLEMELER = {
    "gri": gri_seviye,
    "golge": golge_temizle,
    "adaptive": adaptive_esikle,
    "cizgisiz": cizgileri_sil,
}



def metin_oku(img, psm=6):
    return pytesseract.image_to_string(img, lang="tur", config=f"--psm {psm}")



def main():
    if len(sys.argv) < 2 : 
        print("Kullanım: python src/ocr.py <fiş_fotoğrafı>")
        return

    yol = Path(sys.argv[1])
    img = goruntu_oku(yol)
    if img is None:
        print(f"Görüntü okunamadı: {yol}")
        return

    duz, _, _ = fisi_tara(img)

    cikti_klasoru = Path("outputs")
    cikti_klasoru.mkdir(exist_ok=True)

    goruntuler = {"ham": gri_seviye(img)}
    for ad, fonksiyon in ON_ISLEMELER.items():
        goruntuler[ad] = fonksiyon(duz)

    for ad, g in goruntuler.items():
        metin = metin_oku(g)
        metin_yolu = cikti_klasoru / f"{yol.stem}_{ad}.txt"
        metin_yolu.write_text(metin, encoding="utf-8")
        print(f"\n========== {ad.upper()} ==========")
        print(metin)


    for i, (ad, g) in enumerate(goruntuler.items()):
        plt.subplot(1, len(goruntuler), i + 1)
        plt.imshow(g, cmap="gray")
        plt.title(ad)
        plt.axis("off")
    plt.tight_layout()
    plt.show()


if __name__ == "__main__":
    main()   