# fis-okuma

Fiş ve faturalardan **tarih, saat, fatura/fiş no, toplam KDV ve toplam tutarı** okuyup Excel'e kaydeden bir görüntü işleme projesi. Dijital Görüntü Çözümleme dersi (MAKÜ, 2026–2027 Güz) için hazırlandı.

Fotoğraf, PDF ve canlı kamera görüntüsüyle çalışıyor. Belgenin fiş mi fatura mı olduğunu kendisi ayırıyor; eksik okunan ya da daha önce kaydedilmiş bir belgeyi tabloya eklemiyor.

## Nasıl çalışıyor

```
fotoğraf / PDF / kamera karesi
   │
   ├── scanner.py     belgeyi bul, köşelerini tespit et, düzleştir
   ├── ocr.py         4 farklı ön işleme + Tesseract (Türkçe)
   ├── extract.py     regex ile alanları çıkar, mantık kontrolü yap
   ├── toplu_isle.py  4 sonucu oyla, Excel ve CSV'ye yaz
   └── kamera.py      aynı zinciri canlı görüntüde otomatik çalıştır
```

## Karşılaştığım sorunlar ve çözümler

**Fiş masadan ayrılmıyordu.** Gri seviyede Otsu, açık renk ahşap masayla beyaz fişi aynı sanıyordu. Renk bilgisine geçtim: HSV'nin S (doygunluk) kanalında beyaz kâğıt renksiz, masa ise renkli görünüyor. Buna LAB'ın b (sarılık) kanalını da ekleyip iki maskenin kesişimini aldım.

**Maskede delikler ve parlama lekeleri vardı.** 25×25 kapama ile yazıların açtığı delikleri doldurdum. Masadaki parlamalar için yüksekliğin %60'ı uzunluğunda dikey bir çekirdekle açma yaptım; fiş uzun olduğu için kalıyor, kısa lekeler siliniyor. En son 15×15 açma ile kenarları temizledim.

**Fotoğraflar eğik çekiliyordu.** En büyük konturdan `approxPolyDP` ile 4 köşe buluyorum (buruşuk fişte olmazsa `minAreaRect`), köşeleri sıralayıp `warpPerspective` ile düzleştiriyorum. Tespit hız için 800 px'lik kopyada, düzleştirme orijinal çözünürlükte yapılıyor.

**Gölgeler ve tablo çizgileri OCR'yi bozuyordu.** Tek bir ön işleme her belgede iyi sonuç vermedi, o yüzden dördünü birlikte kullanıyorum: gri, gölge temizleme (arka planı kapama ile tahmin edip bölme), adaptif eşikleme ve tablo çizgisi silme (uzun yatay/dikey çizgileri açma ile bulup beyaza boyama). Dört sonuçtan her alan için en çok tekrar eden değer seçiliyor.

**OCR bazen yanlış rakam okuyordu.** Yanlış bir değer Excel'e girmesin diye kontroller ekledim: tarih son 2 yıl içinde olmalı, KDV / matrah oranı %21'i geçmemeli, alanlardan biri eksikse belge kaydedilmiyor. Toplam, KDV, tarih ve saati (faturada fatura no) aynı olan belge ikinci kez eklenmiyor.

**Fiş ve fatura birbirine benzemiyor.** Düzleştirilen belgenin boy/en oranı 1.8 ve üstüyse fiş, altındaysa fatura sayılıyor. Faturada Tesseract farklı modda çalışıyor ve "Hesaplanan KDV", "Vergiler Dahil Toplam", "Belge No" gibi farklı ifadeler aranıyor. PDF faturalar önce resme çevrilip aynı yoldan geçiyor.

**Kamera görüntüsü kasıyordu, fatura okunmuyordu.** OCR'yi ayrı bir thread'e aldım, görüntü artık donmuyor. Fiş 15 kare boyunca net (Laplacian varyansı ≥ 100) ve sabit kalınca kendiliğinden okunuyor. A4 fatura 1080p kamerada okunamayacak kadar küçük kaldığı için fatura modunda belge bölüm bölüm okunuyor ve bulunan alanlar birleştiriliyor.

## Kurulum

```bash
pip install -r requirements.txt
```

Tesseract'ın Türkçe dil paketiyle kurulu olması gerekiyor (Windows için UB Mannheim sürümü).

## Kullanım

```bash
python src/toplu_isle.py                   # data/raw içindeki fiş ve faturaları okuyup Excel'e ekler
python src/kamera.py 1                     # kamerayla canlı okuma (0: laptop kamerası)
python src/scanner.py data/raw/fis_01.jpeg # maskeyi ve düzleştirilmiş belgeyi gösterir
python src/ocr.py data/raw/fis_01.jpeg     # 4 ön işlemenin görüntüsünü ve OCR metnini karşılaştırır
```

Sonuçlar `outputs/sonuclar.xlsx` ve `outputs/sonuclar.csv` dosyalarına yazılıyor. Daha önce işlenmiş dosyalar tekrar okunmuyor.

Kamerada: `SPACE` elle okur, `F` fiş/fatura modunu değiştirir, `M` maskeyi gösterir, `R` fatura taslağını sıfırlar, `Q` çıkar.

## Test sonuçları

8 fiş fotoğrafından 2'si, 5 PDF faturanın ise 5'i tüm alanlarıyla doğru okundu. Kamerada BİM fişi (iPhone 13 ve laptop kamerasıyla) ve basılı bir e-Arşiv fatura okunup Excel'e eklendi. Okunamayan fişler genelde buruşuk ya da loş ışıkta çekilmişti; bunlarda en az bir alan eksik kaldığı için tabloya yazılmadılar.

## Sınırlar

- Belge beyaz bir zeminin üzerindeyse maske onu arka plandan ayıramıyor.
- Buruşuk fişlerde ve loş ışıkta OCR hataları artıyor.
- PDF'lerin sadece ilk sayfası okunuyor.
- Laptop kamerası fişi telefon kamerasına göre daha geç yakalıyor.
- QR kodu bilerek kullanmadım, amaç değerleri belgenin üzerinden görüntü işleme ile okumaktı.

## Notlar

- Fiş ve fatura görselleri kişisel bilgi içerdiği için `data/raw/` ve `outputs/` repoya eklenmedi.
- Yeni bir fiş formatı için `extract.py`'deki anahtar kelime listelerine, yeni bir ön işleme için `ocr.py`'deki `ON_ISLEMELER` sözlüğüne ekleme yapmak yeterli.
