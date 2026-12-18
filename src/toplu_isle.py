import csv
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path

import cv2
import numpy as np
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font, PatternFill

from scanner import goruntu_oku, fisi_tara
from ocr import ON_ISLEMELER, metin_oku
from extract import bilgileri_cikar


ALANLAR = ["tarih", "saat", "fatura_no", "toplam_kdv", "toplam_tutar"]
CSV_YOLU = Path("outputs") / "sonuclar.csv"
EXCEL_YOLU = Path("outputs") / "sonuclar.xlsx"
EXCEL_BASLIKLAR = ["Dosya", "Belge Türü", "Tarih", "Saat", "Fatura/Fiş No", "Toplam KDV", "Toplam Tutar"]
MIN_GENISLIK, HEDEF_GENISLIK = 450, 700
FIS_ORAN_ESIGI = 1.8


def oylama(sonuclar):
    birlesik = {}
    for alan in ALANLAR:
        degerler = [s[alan] for s in sonuclar if s[alan] is not None]
        if degerler:
            birlesik[alan] = Counter(degerler).most_common(1)[0][0]
        else:
            birlesik[alan] = None
    return birlesik


def belge_turu_bul(duz):
    yukseklik, genislik = duz.shape[:2]
    oran = max(yukseklik, genislik) / min(yukseklik, genislik)
    return "Fiş" if oran >= FIS_ORAN_ESIGI else "Fatura"


def fisi_oku(img_bgr, ham_metin=False):
    duz, _, _ = fisi_tara(img_bgr)
    belge_turu = belge_turu_bul(duz)
    if duz.shape[1] < MIN_GENISLIK:
        olcek = HEDEF_GENISLIK / duz.shape[1]
        duz = cv2.resize(duz, None, fx=olcek, fy=olcek, interpolation=cv2.INTER_CUBIC)
    psm = 6 if belge_turu == "Fiş" else 4
    sonuclar = []
    metinler = {}
    for ad, fonksiyon in ON_ISLEMELER.items():
        metin = metin_oku(fonksiyon(duz), psm)
        metinler[ad] = metin
        min_oran = 0.009 if belge_turu == "Fiş" else 0
        sonuclar.append(bilgileri_cikar(metin, min_oran))
    sonuc = oylama(sonuclar)
    sonuc["belge_turu"] = belge_turu
    if ham_metin:
        return sonuc, metinler
    return sonuc



def fatura_parcasi_oku(img_bgr):
    sonuclar = []
    for fonksiyon in ON_ISLEMELER.values():
        metin = metin_oku(fonksiyon(img_bgr), 4)
        sonuclar.append(bilgileri_cikar(metin, min_kdv_orani=0,sadece_etiketli_tarih=True))
    return oylama(sonuclar)

def pdf_oku(yol):
    import pymupdf
    sayfa = pymupdf.open(str(yol))[0]
    pix = sayfa.get_pixmap(dpi=200)
    img = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, pix.n)
    return cv2.cvtColor(img, cv2.COLOR_RGB2BGR if pix.n == 3 else cv2.COLOR_RGBA2BGR)


def csv_satir_ekle(dosya_adi, bilgiler):
    CSV_YOLU.parent.mkdir(exist_ok=True)
    yeni_dosya = not CSV_YOLU.exists()
    with open(CSV_YOLU, "a", newline="", encoding="utf-8-sig") as f:
        yazici = csv.DictWriter(f, fieldnames=["dosya", "belge_turu"] + ALANLAR,
                                delimiter=";")
        if yeni_dosya:
            yazici.writeheader()
        yazici.writerow({"dosya": dosya_adi, **bilgiler})


def excel_satir_ekle(dosya_adi, bilgiler):
    EXCEL_YOLU.parent.mkdir(exist_ok=True)
    if EXCEL_YOLU.exists():
        kitap = load_workbook(EXCEL_YOLU)
        sayfa = kitap.active
    else:
        kitap = Workbook()
        sayfa = kitap.active
        sayfa.title = "Belgeler"
        sayfa.append(EXCEL_BASLIKLAR)
        for hucre in sayfa[1]:
            hucre.font = Font(bold=True)
        for sutun, genislik in zip("ABCDEFG", [30, 11, 12, 8, 22, 12, 14]):
            sayfa.column_dimensions[sutun].width = genislik

    tarih = None
    if bilgiler["tarih"]:
        tarih = datetime.strptime(bilgiler["tarih"], "%d.%m.%Y").date()

    sayfa.append([dosya_adi, bilgiler["belge_turu"], tarih, bilgiler["saat"],
                  bilgiler["fatura_no"], bilgiler["toplam_kdv"],
                  bilgiler["toplam_tutar"]])

    satir = sayfa.max_row
    sayfa[f"C{satir}"].number_format = "DD.MM.YYYY"
    for sutun in ("F", "G"):
        sayfa[f"{sutun}{satir}"].number_format = "#,##0.00"
    sari = PatternFill(start_color="FFF2CC", end_color="FFF2CC", fill_type="solid")
    for hucre in sayfa[satir][1:]:
        if hucre.value is None:
            hucre.fill = sari

    try:
        kitap.save(EXCEL_YOLU)
    except PermissionError:
        print(f"UYARI: {EXCEL_YOLU} Excel'de açık olduğu için kaydedilemedi. "
              "Dosyayı kapatıp tekrar deneyin.")


def islenmis_dosyalar():
    if not EXCEL_YOLU.exists():
        return set()
    sayfa = load_workbook(EXCEL_YOLU).active
    return {satir[0] for satir in sayfa.iter_rows(min_row=2, values_only=True)}


def ayni_fis_var_mi(bilgiler):
    ikinci = "saat" if bilgiler["belge_turu"] == "Fiş" else "fatura_no"
    anahtarlar = ["toplam_tutar", "toplam_kdv", "tarih", ikinci]
    if any(bilgiler[a] is None for a in anahtarlar) or not EXCEL_YOLU.exists():
        return False

    yeni = (round(bilgiler["toplam_tutar"], 2), round(bilgiler["toplam_kdv"], 2),
            bilgiler["tarih"], str(bilgiler[ikinci]))

    sayfa = load_workbook(EXCEL_YOLU).active
    for _, tur, tarih, saat, no, kdv, toplam in sayfa.iter_rows(min_row=2, values_only=True):
        if tur != bilgiler["belge_turu"] or None in (tarih, kdv, toplam):
            continue
        tarih_str = tarih.strftime("%d.%m.%Y") if hasattr(tarih, "strftime") else str(tarih)
        eski_ikinci = str(saat)[:5] if ikinci == "saat" else str(no)
        eski = (round(toplam, 2), round(kdv, 2), tarih_str, eski_ikinci)
        if eski == yeni:
            return True
    return False


def kaydet(dosya_adi, bilgiler):
    zorunlu = [a for a in ALANLAR if not (a == "saat" and bilgiler["belge_turu"] == "Fatura")]
    if any(bilgiler[a] is None for a in zorunlu):
        return "eksik"
    if ayni_fis_var_mi(bilgiler):
        return "kopya"
    csv_satir_ekle(dosya_adi, bilgiler)
    excel_satir_ekle(dosya_adi, bilgiler)
    return "eklendi"


def main():
    klasor = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("data/raw")
    dosyalar = sorted(p for p in klasor.iterdir()
                      if p.suffix.lower() in {".jpg", ".jpeg", ".png", ".pdf"})
    if not dosyalar:
        print(f"{klasor} içinde fiş/fatura bulunamadı.")
        return

    eskiler = islenmis_dosyalar()
    dosyalar = [p for p in dosyalar if p.name not in eskiler]
    if not dosyalar:
        print("Yeni belge yok, hepsi zaten Excel'de.")
        return

    for i, yol in enumerate(dosyalar, 1):
        print(f"[{i}/{len(dosyalar)}] {yol.name} işleniyor...")
        img = pdf_oku(yol) if yol.suffix.lower() == ".pdf" else goruntu_oku(yol)
        if img is None:
            print("   okunamadı, atlandı")
            continue
        bilgiler = fisi_oku(img)
        durum = kaydet(yol.name, bilgiler)
        if durum == "eklendi":
            print(f"   {bilgiler}")
        elif durum == "kopya":
            print("   Bu belge zaten kayıtlı, eklenmedi.")
        else:
            print(f"   Eksik bilgi var, eklenmedi: {bilgiler}")

    print(f"\nBitti! Sonuçlar: {CSV_YOLU} ve {EXCEL_YOLU}")


if __name__ == "__main__":
    main()