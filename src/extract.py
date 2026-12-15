import re
import sys
import json
from pathlib import Path

from scanner import goruntu_oku, fisi_tara
from ocr import ON_ISLEMELER, metin_oku
from datetime import date

TARIH_RE = re.compile(r"(\d{2})\s?[.,\-]\s?(\d{2})\s?[.,\-]\s?(\d{4})")
SAAT_RE = re.compile(r"(\d{2}):(\d{2})")
FATURA_RE = re.compile(r"F?ATURA\s*[NM][O0]\s*[:.;]?\s*([A-Z0-9]{10,})", re.IGNORECASE)
FIS_NO_RE = re.compile(r"F[İI1][ŞS]\s*N[O0]\s*[:.;]?\s*(\d{1,6})", re.IGNORECASE)
TOPLAM_ANAHTARLARI = [
    r"Dahil\s*Tutar",                 
    r"Genel\s*Toplam",                 
    r"[ÖO]denecek\s*Tutar",            
    r"Toplam\s*Tutar",
    r"^\W*T[O0A]PLA[MN]?\b(?!\s*K)",  
]

TUTAR_RE = re.compile(r"(\d{1,3}(?:[.,]\d{3})*\s?[.,;:\s]\s?\d{2})(?!\d)")


def tutar_cevir(metin):
    metin = metin.replace(" ", ".")      
    kurus = metin[-2:]                     
    tam = re.sub(r"\D", "", metin[:-2])   
    return float(f"{tam}.{kurus}")

def tarih_bul(metin):
    bugun = date.today()
    for eslesme in TARIH_RE.finditer(metin):
        gun, ay, yil = map(int, eslesme.groups())
        try:
            tarih = date(yil, ay, gun)      
        except ValueError:
            continue
        if not (bugun.year - 2 <= tarih.year and tarih <= bugun):
            continue
        devami = metin[eslesme.end():eslesme.end() + 10]
        saat = SAAT_RE.search(devami)
        saat_str = None
        if saat and int(saat.group(1)) < 24 and int(saat.group(2)) < 60:
            saat_str = f"{saat.group(1)}:{saat.group(2)}"
        return tarih.strftime("%d.%m.%Y"), saat_str
    return None, None


def satirdaki_tutar(metin, anahtar_re):
    for satir in metin.splitlines():
        if re.search(anahtar_re, satir, re.IGNORECASE):
            tutarlar = TUTAR_RE.findall(satir)
            if tutarlar:
                return tutar_cevir(tutarlar[-1])
    return None

def ilk_bulunan_tutar(metin, anahtarlar):
    for anahtar in anahtarlar:
        tutar = satirdaki_tutar(metin, anahtar)
        if tutar is not None:
            return tutar
    return None

def bilgileri_cikar(metin):
    tarih, saat = tarih_bul(metin)
    fatura = FATURA_RE.search(metin) or FIS_NO_RE.search(metin)
    kdv = satirdaki_tutar(metin, r"T[O0A]PLA\w*\s+K\w*|T[O0A]P\s*K\S{0,2}V")
    toplam = ilk_bulunan_tutar(metin, TOPLAM_ANAHTARLARI)


    if kdv is not None and toplam is not None:
        matrah = toplam - kdv
        if matrah <= 0 or not (0.009 <= kdv / matrah <= 0.21):
            kdv, toplam = None, None

    return {
        "tarih": tarih,
        "saat": saat,
        "fatura_no": fatura.group(1).upper() if fatura else None,
        "toplam_kdv": kdv,
        "toplam_tutar": toplam,
    }



def main():
    if len(sys.argv) < 2:
        print("Kullanım: python src/extract.py <fiş_fotoğrafı>")
        return
    yol = Path(sys.argv[1])
    img = goruntu_oku(yol)
    if img is None:
        print(f"Görüntü okunamadı: {yol}")
        return
    duz, _, _ = fisi_tara(img)

    for ad, fonksiyon in ON_ISLEMELER.items():
        metin = metin_oku(fonksiyon(duz))
        bilgiler = bilgileri_cikar(metin)
        print(f"\n===== {ad.upper()} =====")
        print(json.dumps(bilgiler, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()    



