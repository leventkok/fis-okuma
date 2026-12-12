import re
import sys
import json
from pathlib import Path

from scanner import goruntu_oku, fisi_tara
from ocr import ON_ISLEMELER, metin_oku


TARIH_RE = re.compile(r"(\d{2})\s?[.,\-]\s?(\d{2})\s?[.,\-]\s?(\d{4})")
SAAT_RE = re.compile(r"(\d{2}):(\d{2})")
FATURA_RE = re.compile(r"FATURA\s*NO\s*[:.;]?\s*([A-Z0-9]{10,})", re.IGNORECASE)
TUTAR_RE = re.compile(r"(\d{1,3}(?:[.,]\d{3})*\s?[.,]\s?\d{2})(?!\d)")


def tutar_cevir(metin):
    metin = metin.replace(" ", "")
    tam, kurus = metin[:-3], metin[-2:]
    tam = tam.replace(".", "").replace(",", "")
    return float(f"{tam}.{kurus}")


def tarih_bul(metin):
    for eslesme in TARIH_RE.finditer(metin):
        gun, ay, yil = map(int, eslesme.groups())
        if 1 <= gun <= 31 and 1 <= ay <= 12 and 2020 <= yil <= 2030:
            devami = metin[eslesme.end():eslesme.end() + 10]
            saat = SAAT_RE.search(devami)
            saat_str = None
            if saat and int(saat.group(1)) < 24 and int(saat.group(2)) < 60:
                saat_str = f"{saat.group(1)}:{saat.group(2)}"
            return f"{gun:02d}.{ay:02d}.{yil}", saat_str
    return None, None


def satirdaki_tutar(metin, anahtar_re):
    for satir in metin.splitlines():
        if re.search(anahtar_re, satir, re.IGNORECASE):
            tutarlar = TUTAR_RE.findall(satir)
            if tutarlar:
                return tutar_cevir(tutarlar[-1])
    return None

def bilgileri_cikar(metin):
    tarih, saat = tarih_bul(metin)
    fatura = FATURA_RE.search(metin)
    return {
        "tarih": tarih,
        "saat": saat,
        "fatura_no": fatura.group(1).upper() if fatura else None,
        "toplam_kdv": satirdaki_tutar(metin, r"TOPLA\w*\s+K\w*"),
        "toplam_tutar": satirdaki_tutar(metin, r"Dahil\s*Tutar"),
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



