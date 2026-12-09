import sys
from pathlib import Path
import cv2
import numpy as np
import matplotlib.pyplot as plt

ISLEME_YUKSEKLIGI = 800

def goruntu_oku(yol):
    veri = np.fromfile(str(yol), dtype=np.uint8)
    return cv2.imdecode(veri, cv2.IMREAD_COLOR)

def goruntu_kaydet(yol, img):
    uzanti = Path(yol).suffix
    basarili, veri = cv2.imencode(uzanti, img)
    if basarili:
        veri.tofile(str(yol))
    return basarili


def fis_maskesi(bgr):
    hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)
    doygunluk = cv2.GaussianBlur(hsv[:, :, 1], (5, 5), 0)

    lab = cv2.cvtColor(bgr, cv2.COLOR_BGR2LAB)
    sarilik = cv2.GaussianBlur(lab[:, :, 2], (5, 5), 0)
    
    _, maske_s = cv2.threshold(doygunluk, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    _, maske_b = cv2.threshold(sarilik, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)

    maske = cv2.bitwise_and(maske_s, maske_b)

    kernel_buyuk = cv2.getStructuringElement(cv2.MORPH_RECT, (25, 25))
    maske = cv2.morphologyEx(maske, cv2.MORPH_CLOSE, kernel_buyuk)

    yukseklik = maske.shape[0]
    kernel_dikey = cv2.getStructuringElement(cv2.MORPH_RECT, (1, int(yukseklik * 0.6)))
    maske = cv2.morphologyEx(maske, cv2.MORPH_OPEN, kernel_dikey)

    kernel_kucuk = cv2.getStructuringElement(cv2.MORPH_RECT, (15,15))
    maske = cv2.morphologyEx(maske, cv2.MORPH_OPEN, kernel_kucuk)
    return maske



def fis_koselerini_bul(maske):
    konturlar, _ = cv2.findContours(maske, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not konturlar:
        return None

    en_buyuk = max(konturlar, key=cv2.contourArea)

    if cv2.contourArea(en_buyuk) < 0.10 * maske.shape[0] * maske.shape[1]:
        return None

    cevre = cv2.arcLength(en_buyuk, True)
    yaklasik = cv2.approxPolyDP(en_buyuk, 0.02 * cevre, True)

    if len(yaklasik) == 4:
        return yaklasik.reshape(4,2)
    
    return cv2.boxPoints(cv2.minAreaRect(en_buyuk))


def kose_sirala(pts):
    pts = np.asarray(pts, dtype="float32").reshape(4,2)
    toplam = pts.sum(axis=1)
    fark = np.diff(pts, axis=1).ravel()

    sirali = np.zeros((4,2), dtype="float32")
    sirali[0] = pts[np.argmin(toplam)]
    sirali[1] = pts[np.argmin(fark)]
    sirali[2] = pts[np.argmax(toplam)]
    sirali[3] = pts[np.argmax(fark)]
    return sirali

def perspektif_duzelt(img, koseler):
    sol_ust, sag_ust, sag_alt, sol_alt = koseler


    genislik = int(max(np.linalg.norm(sag_ust - sol_ust), np.linalg.norm(sag_alt - sol_alt)))

    yukseklik = int(max(np.linalg.norm(sol_alt - sol_ust), np.linalg.norm(sag_alt - sag_ust)))

    hedef = np.array([[0,0], [genislik - 1, 0], [genislik - 1, yukseklik -1 ], [0, yukseklik - 1]], dtype="float32")

    M = cv2.getPerspectiveTransform(koseler, hedef)
    return cv2.warpPerspective(img, M, (genislik, yukseklik))


def fisi_tara(img_bgr):
    oran = img_bgr.shape[0] / ISLEME_YUKSEKLIGI 

    kucuk = cv2.resize(img_bgr, (int(img_bgr.shape[1] / oran), ISLEME_YUKSEKLIGI))

    maske = fis_maskesi(kucuk)

    koseler = fis_koselerini_bul(maske)

    if koseler is None:
        print("UYARI: Fiş bulunamadı.")
        return img_bgr, maske, None

    koseler = kose_sirala(koseler)

    duz = perspektif_duzelt(img_bgr, (koseler * oran).astype("float32"))

    return duz, maske, koseler


def main():
    if len(sys.argv) < 2:
        print("Kullanım: python src/scanner.py <fiş_fotoğrafı>")
        return

    yol = Path(sys.argv[1])
    img = goruntu_oku(yol)
    if img is None:
        print(f"Görüntü okunamadı: {yol}")
        return

    duz, maske, koseler = fisi_tara(img)
    cikti_klasoru = Path("outputs")
    cikti_klasoru.mkdir(exist_ok=True)
    cikti_yolu = cikti_klasoru / f"{yol.stem}_duz.png"
    goruntu_kaydet(cikti_yolu, duz)
    print(f"Kaydedildi: {cikti_yolu}")
    oran = img.shape[0] / ISLEME_YUKSEKLIGI
    kucuk = cv2.resize(img, (int(img.shape[1] / oran), ISLEME_YUKSEKLIGI))
    if koseler is not None:
        cv2.polylines(kucuk, [koseler.astype(int)], True, (0, 255, 0), 3)

    basliklar = ["Orijinal + Köşeler", "Maske", "Düzleştirilmiş Fiş"]
    goruntuler = [cv2.cvtColor(kucuk, cv2.COLOR_BGR2RGB), maske,
                  cv2.cvtColor(duz, cv2.COLOR_BGR2RGB)]
    for i, (baslik, g) in enumerate(zip(basliklar, goruntuler)):
        plt.subplot(1, 3, i + 1)
        plt.imshow(g, cmap="gray" if g.ndim == 2 else None)
        plt.title(baslik)
        plt.axis("off")
    plt.tight_layout()
    plt.show()


if __name__ == "__main__":
    main()