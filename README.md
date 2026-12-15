# Fiş Okuma

Dijital Görüntü Çözümleme dersi projesi. Fiş fotoğraflarından ya da kameradan tarih, saat, fatura no, KDV ve toplam tutarı okuyup Excel'e kaydediyor.

Fişi bulmak için HSV'nin S kanalı ve LAB'ın b kanalı üzerinde OTSU eşikleme + morfolojik işlemler kullanıldı (gri seviyede ahşap masa ile fiş ayrılamadı). Sonra kontur bulma ve perspektif dönüşümü ile fiş düzleştiriliyor, gölge temizleme ve adaptive threshold ile ön işlenip Tesseract ile okunuyor. Bilgiler regex ile çıkarılıyor.

## Kurulum

    pip install -r requirements.txt

Tesseract'ın Türkçe dil paketiyle kurulu olması gerekiyor (Windows için UB Mannheim sürümü).

## Kullanım

    python src/scanner.py data/raw/fis_01.jpeg   # fişi bulup düzleştirme
    python src/ocr.py data/raw/fis_01.jpeg       # ön işleme yöntemlerini karşılaştırma
    python src/toplu_isle.py                     # data/raw'daki fişleri Excel'e ekleme
    python src/kamera.py 1                       # kamerayla canlı okuma

Kamerada fiş net ve sabit tutulunca otomatik okunuyor. SPACE elle okur, M maskeyi gösterir, Q çıkar.

## Notlar

- Fiş fotoğrafları kişisel bilgi içerdiği için repoya eklenmedi.
- Fiş beyaz zemin üzerindeyse iyi ayrılamıyor, ahşap ya da koyu zemin gerekiyor.
- Buruşuk fişlerde ve düşük çözünürlüklü kameralarda OCR hataları artıyor.
- Şimdilik e-Arşiv faturaları ve yazar kasa fişleri destekleniyor.
