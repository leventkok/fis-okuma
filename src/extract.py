import re
import sys
import json
from datetime import date
from pathlib import Path

from scanner import goruntu_oku, fisi_tara
from ocr import ON_ISLEMELER, metin_oku

TARIH_RE = re.compile(r"(\d{2})\s?[./,\-]\s?(\d{2})\s?[./,\-]\s?(\d{4})")
ISO_TARIH_RE = re.compile(r"(\d{4})-(\d{2})-(\d{2})")
SAAT_RE = re.compile(r"(\d{2}):(\d{2})")
SAAT_ANAHTAR_RE = re.compile(r"(?:Saat|Zaman|D[üu]zenle)\w*\s*[:.]?\s*(\d{2}):(\d{2})", re.IGNORECASE)
SAAT_ANAHTAR_RE = re.compile(r"(?:Saat|Zaman)\w*\s*[:.]?\s*(\d{2}):(\d{2})", re.IGNORECASE)
TARIH_ANAHTAR_RE = re.compile(r"(?:Fatura|D[üu]zenle\w*)\s*Tarih|^\W*Tarih\b", re.IGNORECASE | re.MULTILINE)
ETIKETLI_TARIH_RE = re.compile(r"(\S+)?\s*Tarih\w*\s*[:.]?\s*\d{2}\s?[./\-]", re.IGNORECASE)
BASKA_TARIH_RE = re.compile(r"Sipari|[ÖO]deme|Kargo|G[öo]nderi|Vade|[İI]rsaliye", re.IGNORECASE)
FATURA_RE = re.compile(r"F?ATURA\s*[NM][O0]\s*[:.;]?\s*([A-Z0-9]{10,})", re.IGNORECASE)
BELGE_NO_RE = re.compile(r"BELGE\s*N[O0]\s*[^A-Z0-9\n]{0,4}([A-Z]{2,3}\d{10,})", re.IGNORECASE)
FIS_NO_RE = re.compile(r"F[İI1][ŞS]\s*N[O0]\s*[:.;]?\s*(\d{1,6})", re.IGNORECASE)

TOPLAM_ANAHTARLARI = [
    r"Dahil\s*Tutar",                  
    r"[ÖO]denecek\s*Tutar",            
    r"Vergiler?\s*Dahil\s*Toplam",    
    r"Genel\s*Toplam",
    r"Toplam\s*Tutar",
    r"^\W*T[O0A]PLA[MN]?\b(?!\s*K)",   
]

KDV_ANAHTARLARI = [
    r"T[O0A]PLA\w*\s+K\w*|T[O0A]P\s*K\S{0,2}V",   
    r"Hesaplanan\s*K\w*",                          
    r"^\W*KDV\s*\(",                               
]
MATRAH_ANAHTARLARI = [
    r"Vergi\s*Hari[çc]",
    r"Vergiler\s*[ÖO]ncesi",
    r"NET\s*TOPLAM",
    r"ARA\s*TUTAR",
]

TUTAR_RE = re.compile(r"(\d{1,3}(?:[.,]\d{3})*\s?[.,;:\s]\s?\d{2})(?!\d)")


def tutar_cevir(metin):
    metin = metin.replace(" ", ".")
    kurus = metin[-2:]
    tam = re.sub(r"\D", "", metin[:-2])
    return float(f"{tam}.{kurus}")


def satirdaki_tarih(satir):
    bugun = date.today()
    adaylar = [(e.start(), int(e[1]), int(e[2]), int(e[3]), e.end())
               for e in TARIH_RE.finditer(satir)]
    adaylar += [(e.start(), int(e[3]), int(e[2]), int(e[1]), e.end())
                for e in ISO_TARIH_RE.finditer(satir)]
    for _, gun, ay, yil, bitis in sorted(adaylar):
        try:
            tarih = date(yil, ay, gun)
        except ValueError:
            continue
        if bugun.year - 2 <= tarih.year and tarih <= bugun:
            return tarih, satir[bitis:]
    return None, ""


def tarih_bul(metin, sadece_etiketli=False):
    satirlar = metin.splitlines()
    oncelikli = [s for s in satirlar if TARIH_ANAHTAR_RE.search(s)]
    for satir in satirlar:
        e = ETIKETLI_TARIH_RE.search(satir)
        if e and not (e.group(1) and BASKA_TARIH_RE.search(e.group(1))):
            oncelikli.append(satir)
    aranacak = oncelikli if sadece_etiketli else oncelikli + satirlar
    for satir in aranacak:
        tarih, devami = satirdaki_tarih(satir)
        if tarih is None:
            continue
        saat = SAAT_RE.search(devami[:10]) or SAAT_ANAHTAR_RE.search(metin)
        saat_str = None
        if saat and int(saat.group(1)) < 24 and int(saat.group(2)) < 60:
            saat_str = f"{saat.group(1)}:{saat.group(2)}"
        return tarih.strftime("%d.%m.%Y"), saat_str
    return None, None



def satirdaki_tutar(metin, anahtar_re):
    for satir in metin.splitlines():
        if re.search(anahtar_re, satir, re.IGNORECASE):
            satir = re.sub(r"\([^)]*\)", " ", satir)
            tutarlar = TUTAR_RE.findall(satir)
            if tutarlar:
                return tutar_cevir(tutarlar[-1])
    return None


def satirlardaki_toplam(metin, anahtar_re):
    toplam, bulundu = 0.0, False
    for satir in metin.splitlines():
        if re.search(anahtar_re, satir, re.IGNORECASE):
            tutar = satirdaki_tutar(satir, anahtar_re)
            if tutar is not None:
                toplam += tutar
                bulundu = True
    return round(toplam, 2) if bulundu else None

def ilk_bulunan_tutar(metin, anahtarlar):
    for anahtar in anahtarlar:
        tutar = satirdaki_tutar(metin, anahtar)
        if tutar is not None:
            return tutar
    return None


def bilgileri_cikar(metin, min_kdv_orani=0.009, sadece_etiketli_tarih=False):
    tarih, saat = tarih_bul(metin, sadece_etiketli_tarih)
    fatura = (FATURA_RE.search(metin) or BELGE_NO_RE.search(metin)
              or FIS_NO_RE.search(metin))

    kdv = satirdaki_tutar(metin, KDV_ANAHTARLARI[0])
    if kdv is None:
        kdv = satirlardaki_toplam(metin, KDV_ANAHTARLARI[1])
    if kdv is None:
        kdv = satirdaki_tutar(metin, KDV_ANAHTARLARI[2])
    toplam = ilk_bulunan_tutar(metin, TOPLAM_ANAHTARLARI)

    if kdv is None and toplam is not None:
        matrah = ilk_bulunan_tutar(metin, MATRAH_ANAHTARLARI)
        if matrah is not None and matrah < toplam:
            kdv = round(toplam - matrah, 2)

    if kdv is not None and toplam is not None:
        matrah = toplam - kdv
        if matrah <= 0 or not (min_kdv_orani <= kdv / matrah <= 0.21):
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