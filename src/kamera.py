
import sys
import threading
from datetime import datetime
from pathlib import Path



import cv2

from scanner import (ISLEME_YUKSEKLIGI, fis_maskesi, fis_koselerini_bul,kose_sirala, perspektif_duzelt, goruntu_kaydet)
from toplu_isle import fisi_oku, fatura_parcasi_oku, kaydet, EXCEL_YOLU, ALANLAR
PENCERE = "Fis/Fatura Okuma - F: mod | SPACE: oku | M: maske | R: sifirla | Q: cikis"
YESIL, KIRMIZI, SARI = (0, 200, 0), (0, 0, 255), (0, 220, 255)
BEYAZ, SIYAH = (255, 255, 255), (0, 0, 0)
KAYIT_KLASORU = Path("outputs") / "kamera"


MIN_ALAN, MAX_ALAN = 0.05, 0.70   
MIN_DIKDORTGEN = 0.85             
NETLIK_ESIGI = 100                

SABIT_KARE_SAYISI = 15   
MAX_HAREKET = 20         
BOS_KARE_SAYISI = 10    

FATURA_HAREKET_ESIGI = 13
FATURA_YENI_PARCA = 25     


def fis_kontrol(kucuk):

    maske = fis_maskesi(kucuk)
    konturlar, _ = cv2.findContours(maske, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not konturlar:
        return None, 0, "yok"
    en_buyuk = max(konturlar, key=cv2.contourArea)

    alan_orani = cv2.contourArea(en_buyuk) / (maske.shape[0] * maske.shape[1])
    if not MIN_ALAN < alan_orani < MAX_ALAN:
        return None, 0, "yok"
    _, _, kutu_g, _ = cv2.boundingRect(en_buyuk)
    if kutu_g > 0.95 * maske.shape[1]:
        return None, 0, "yok"

    (w, h) = cv2.minAreaRect(en_buyuk)[1]
    if cv2.contourArea(en_buyuk) / (w * h + 1e-6) < MIN_DIKDORTGEN:
        return None, 0, "yok"

    koseler = fis_koselerini_bul(maske)
    if koseler is None:
        return None, 0, "yok"
    koseler = kose_sirala(koseler)


    duz = perspektif_duzelt(kucuk, koseler)
    gri = cv2.cvtColor(duz, cv2.COLOR_BGR2GRAY)
    netlik = cv2.Laplacian(gri, cv2.CV_64F).var()
    durum = "iyi" if netlik >= NETLIK_ESIGI else "bulanik"
    return koseler, netlik, durum


def kareyi_isaretle(kare, maske_goster=False):

    oran = kare.shape[0] / ISLEME_YUKSEKLIGI
    kucuk = cv2.resize(kare, (int(kare.shape[1] / oran), ISLEME_YUKSEKLIGI))
    koseler, netlik, durum = fis_kontrol(kucuk)

    ekran = kare.copy()
    if durum == "yok":
        yazi_yaz(ekran, "Fis bulunamadi", (20, 40), KIRMIZI)
    else:
        renk = YESIL if durum == "iyi" else SARI
        cv2.polylines(ekran, [(koseler * oran).astype(int)], True, renk, 4)
        if durum == "iyi":
            yazi_yaz(ekran, f"Fis bulundu (netlik {netlik:.0f}) - SPACE ile oku",
                     (20, 40), YESIL)
        else:
            yazi_yaz(ekran, f"Bulanik (netlik {netlik:.0f}) - sabit tut / uzaklastir",
                     (20, 40), SARI)


    if maske_goster:
        maske = cv2.cvtColor(fis_maskesi(kucuk), cv2.COLOR_GRAY2BGR)
        k = cv2.resize(maske, (ekran.shape[1] // 4, ekran.shape[0] // 4))
        ekran[0:k.shape[0], ekran.shape[1] - k.shape[1]:] = k
    tam_koseler = koseler * oran if koseler is not None else None
    return ekran, durum, tam_koseler


def yazi_yaz(img, metin, konum, renk):
    (g, y), _ = cv2.getTextSize(metin, cv2.FONT_HERSHEY_SIMPLEX, 0.8, 2)
    x0, y0 = konum
    cv2.rectangle(img, (x0 - 5, y0 - y - 8), (x0 + g + 5, y0 + 8), SIYAH, -1)
    cv2.putText(img, metin, konum, cv2.FONT_HERSHEY_SIMPLEX, 0.8, renk, 2)


def sonucu_ciz(ekran, bilgiler):
    satirlar = [
        f"Belge      : {bilgiler.get('belge_turu', '-').replace('ş', 's')}",
        f"Tarih      : {bilgiler['tarih'] or '-'}",
        f"Saat       : {bilgiler['saat'] or '-'}",
        f"Fatura No  : {bilgiler['fatura_no'] or '-'}",
        f"Toplam KDV : {bilgiler['toplam_kdv'] or '-'}",
        f"Toplam     : {bilgiler['toplam_tutar'] or '-'}",
    ]
    y = ekran.shape[0] - 30 * len(satirlar) - 10
    for satir in satirlar:
        renk = KIRMIZI if satir.endswith(": -") else BEYAZ
        yazi_yaz(ekran, satir, (20, y), renk)
        y += 30


def fatura_karesi_isaretle(kare, onceki_kucuk):
    kucuk = cv2.resize(kare, (480, 270))
    gri = cv2.cvtColor(kucuk, cv2.COLOR_BGR2GRAY)
    netlik = cv2.Laplacian(gri, cv2.CV_64F).var()
    hareket = cv2.absdiff(gri, onceki_kucuk).mean() if onceki_kucuk is not None else 999
    return netlik, hareket, gri


def fatura_parcasi_isle(kare, sonuc_kutusu):
    parca = fatura_parcasi_oku(kare)
    print(f"Fatura parcasi okundu: {parca}")
    sonuc_kutusu["parca"] = parca


def taslagi_kontrol_et(taslak):
    kdv, toplam = taslak["toplam_kdv"], taslak["toplam_tutar"]
    if kdv is not None and toplam is not None:
        matrah = toplam - kdv
        if matrah <= 0 or not (0 <= kdv / matrah <= 0.21):
            taslak["toplam_kdv"] = taslak["toplam_tutar"] = None


def bos_taslak():
    taslak = {alan: None for alan in ALANLAR}
    taslak["belge_turu"] = "Fatura"
    return taslak


def ilerleme_ciz(ekran, oran):

    x0, y0, g, y = 20, 60, 300, 16
    cv2.rectangle(ekran, (x0, y0), (x0 + g, y0 + y), BEYAZ, 2)
    cv2.rectangle(ekran, (x0, y0), (x0 + int(g * oran), y0 + y), YESIL, -1)

def oku_ve_kaydet(kare, sonuc_kutusu):
    sonuc, metinler = fisi_oku(kare, ham_metin=True)

    print("\n" + "=" * 20 + " OCR METNI " + "=" * 20)
    print(metinler["golge"])
    print("=" * 51)

    zaman = datetime.now().strftime("%Y%m%d_%H%M%S")
    dosya_adi = f"kamera_{zaman}.jpg"
    durum = kaydet(dosya_adi, sonuc)
    if durum == "eklendi":
        goruntu_kaydet(KAYIT_KLASORU / dosya_adi, kare)
        (KAYIT_KLASORU / f"kamera_{zaman}.txt").write_text(metinler["golge"],
                                                           encoding="utf-8")
        print(f"{dosya_adi}: {sonuc}")
        print(f"   -> {EXCEL_YOLU} dosyasına eklendi")
    elif durum == "kopya":
        print(f"Bu fiş zaten kayıtlı, eklenmedi: {sonuc}")
    else:
        print(f"Eksik bilgi var, eklenmedi. Fişi tekrar gösterin: {sonuc}")
    sonuc_kutusu["durum"] = durum
    sonuc_kutusu["sonuc"] = sonuc



def main():
    kamera_no = int(sys.argv[1]) if len(sys.argv) > 1 else 0

    kamera = cv2.VideoCapture(kamera_no, cv2.CAP_DSHOW)
    kamera.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
    kamera.set(cv2.CAP_PROP_FRAME_WIDTH, 1920)
    kamera.set(cv2.CAP_PROP_FRAME_HEIGHT, 1080)
    kamera.set(cv2.CAP_PROP_AUTOFOCUS, 1)
    if not kamera.isOpened():
        print(f"Kamera {kamera_no} açılamadı.")
        return

    genislik = int(kamera.get(cv2.CAP_PROP_FRAME_WIDTH))
    yukseklik = int(kamera.get(cv2.CAP_PROP_FRAME_HEIGHT))
    print(f"Kamera açıldı: {genislik}x{yukseklik}")
    print("Fiş modu: fişi net ve sabit tutun, otomatik okunur.")
    print("F: fiş/fatura modu | SPACE: elle oku | M: maske | R: faturayı sıfırla | Q: çıkış")

    KAYIT_KLASORU.mkdir(parents=True, exist_ok=True)
    son_sonuc = None
    son_durum = None
    maske_goster = False

    sabit_sayac = 0
    bos_sayac = 0
    onceki_koseler = None
    okundu = False
    okuma_thread = None
    sonuc_kutusu = {}
    fatura_modu = False
    taslak = bos_taslak()    
    onceki_kucuk = None

    while True:
        basarili, kare = kamera.read()
        if not basarili:
            print("Kameradan görüntü alınamadı.")
            break

        okuniyor = okuma_thread is not None and okuma_thread.is_alive()

        if not fatura_modu:
            ekran, durum, koseler = kareyi_isaretle(kare, maske_goster)
            if durum == "yok":
                bos_sayac += 1
                sabit_sayac = 0
                if bos_sayac >= BOS_KARE_SAYISI:
                    okundu = False
            else:
                bos_sayac = 0
                hareket = (abs(koseler - onceki_koseler).mean()
                           if onceki_koseler is not None else 999)
                if durum == "iyi" and hareket < MAX_HAREKET:
                    sabit_sayac += 1
                else:
                    sabit_sayac = 0
            onceki_koseler = koseler
        else:
            ekran = kare.copy()
            netlik, hareket, onceki_kucuk = fatura_karesi_isaretle(kare, onceki_kucuk)
            durum = "iyi" if netlik >= NETLIK_ESIGI else "bulanik"
            if hareket > FATURA_YENI_PARCA:
                okundu = False     
            if durum == "iyi" and hareket < FATURA_HAREKET_ESIGI:
                sabit_sayac += 1
            else:
                sabit_sayac = 0
            yazi_yaz(ekran, "FATURA MODU - eksik alanlarin oldugu bolume yaklasin",
                     (20, 40), YESIL if durum == "iyi" else SARI)
            sonucu_ciz(ekran, taslak)
        if "sonuc" in sonuc_kutusu:
            son_sonuc = sonuc_kutusu.pop("sonuc")
            son_durum = sonuc_kutusu.pop("durum")
            if son_durum == "eksik":
                okundu = False
        if "parca" in sonuc_kutusu:
            parca = sonuc_kutusu.pop("parca")
            for alan in ALANLAR:
                if taslak[alan] is None and parca[alan] is not None:
                    taslak[alan] = parca[alan]
            taslagi_kontrol_et(taslak)
            if all(taslak[a] is not None for a in ["tarih", "fatura_no",
                                                     "toplam_kdv", "toplam_tutar"]):
                zaman = datetime.now().strftime("%Y%m%d_%H%M%S")
                dosya_adi = f"kamera_fatura_{zaman}.jpg"
                son_durum = kaydet(dosya_adi, taslak)
                son_sonuc = dict(taslak)
                print(f"Fatura tamamlandı ({son_durum}): {taslak}")
                if son_durum == "eklendi":
                    goruntu_kaydet(KAYIT_KLASORU / dosya_adi, kare)
                taslak = bos_taslak()

        if okuniyor:
            yazi_yaz(ekran, "Okunuyor, bekleyin...", (20, 80), BEYAZ)
        elif okundu and durum != "yok":
            mesaj = ("Okundu - baska bir bolume gecin" if fatura_modu
                     else "Okundu - yeni fis icin bu fisi kaldirin")
            yazi_yaz(ekran, mesaj, (20, 80), BEYAZ)
        elif sabit_sayac > 0:
            ilerleme_ciz(ekran, min(1.0, sabit_sayac / SABIT_KARE_SAYISI))

        if son_sonuc and not fatura_modu:
            sonucu_ciz(ekran, son_sonuc)
        if son_durum:
            mesajlar = {"eklendi": ("Excel'e eklendi", YESIL),
                        "kopya": ("Bu belge zaten kayitli - eklenmedi", SARI),
                        "eksik": ("Eksik bilgi - eklenmedi, tekrar deneniyor", KIRMIZI)}
            metin, renk = mesajlar[son_durum]
            yazi_yaz(ekran, metin, (20, ekran.shape[0] - 30 * 6 - 50), renk)
        cv2.imshow(PENCERE, ekran)

        tus = cv2.waitKey(1) & 0xFF
        if tus == ord("q"):
            break
        if tus == ord("m"):
            maske_goster = not maske_goster
        if tus == ord("f"):
            fatura_modu = not fatura_modu
            taslak = bos_taslak()
            son_sonuc, son_durum = None, None
            sabit_sayac, okundu = 0, False
            print("Fatura modu" if fatura_modu else "Fiş modu")
        if tus == ord("r"):
            taslak = bos_taslak()
            print("Fatura taslağı sıfırlandı.")

        otomatik = sabit_sayac >= SABIT_KARE_SAYISI and not okundu
        elle = tus == ord(" ")

        if (otomatik or elle) and not okuniyor:
            if fatura_modu:
                hedef = fatura_parcasi_isle
            else:
                if elle and durum != "iyi":
                    print("UYARI: Fiş bulunamadı ya da bulanık, sonuç hatalı olabilir.")
                hedef = oku_ve_kaydet
            okuma_thread = threading.Thread(target=hedef, args=(kare.copy(), sonuc_kutusu))
            okuma_thread.start()
            okundu = True
            sabit_sayac = 0

    if okuma_thread is not None:
        okuma_thread.join()
    kamera.release()
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()