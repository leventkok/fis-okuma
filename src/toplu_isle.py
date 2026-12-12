"""
Adım 4: Klasördeki tüm fişleri okuyup sonuçları CSV dosyasına yazma.

Kullanım:
    python src/toplu_isle.py
"""
import csv
import sys
from collections import Counter
from pathlib import Path

from scanner import goruntu_oku, fisi_tara
from ocr import ON_ISLEMELER, metin_oku
from extract import bilgileri_cikar

ALANLAR = ["tarih", "saat", "fatura_no", "toplam_kdv", "toplam_tutar"]
CSV_YOLU = Path("outputs") / "sonuclar.csv"


def oylama(sonuclar):    
    birlesik = {}
    for alan in ALANLAR:
        degerler = [s[alan] for s in sonuclar if s[alan] is not None]
        if degerler:
            birlesik[alan] = Counter(degerler).most_common(1)[0][0]
        else:
            birlesik[alan] = None
    return birlesik


def fisi_oku(img_bgr):
    duz, _, _ = fisi_tara(img_bgr)
    sonuclar = []
    for fonksiyon in ON_ISLEMELER.values():
        metin = metin_oku(fonksiyon(duz))
        sonuclar.append(bilgileri_cikar(metin))
    return oylama(sonuclar)


def csv_satir_ekle(dosya_adi, bilgiler):
    CSV_YOLU.parent.mkdir(exist_ok=True)
    yeni_dosya = not CSV_YOLU.exists()
    with open(CSV_YOLU, "a", newline="", encoding="utf-8-sig") as f:
        yazici = csv.DictWriter(f, fieldnames=["dosya"] + ALANLAR, delimiter=";")
        if yeni_dosya:
            yazici.writeheader()
        yazici.writerow({"dosya": dosya_adi, **bilgiler})


def main():
    klasor = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("data/raw")
    dosyalar = sorted(p for p in klasor.iterdir()
                      if p.suffix.lower() in {".jpg", ".jpeg", ".png"})
    if not dosyalar:
        print(f"{klasor} içinde fiş fotoğrafı bulunamadı.")
        return

    if CSV_YOLU.exists():
        CSV_YOLU.unlink()

    for i, yol in enumerate(dosyalar, 1):
        print(f"[{i}/{len(dosyalar)}] {yol.name} işleniyor...")
        img = goruntu_oku(yol)
        if img is None:
            print("   okunamadı, atlandı")
            continue
        bilgiler = fisi_oku(img)
        csv_satir_ekle(yol.name, bilgiler)
        print(f"   {bilgiler}")

    print(f"\nBitti! Sonuçlar: {CSV_YOLU}")


if __name__ == "__main__":
    main()