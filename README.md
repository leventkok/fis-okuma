# Fiş ve Fatura Okuma

Dijital Görüntü Çözümleme dersi projesi. Fiş ve fatura fotoğraflarından, PDF faturalardan ya da kameradan tarih, saat, fatura/fiş no, KDV ve toplam tutarı okuyup Excel'e kaydediyor.

Belgeyi bulmak için HSV'nin S kanalı ve LAB'ın b kanalı üzerinde OTSU eşikleme + morfolojik işlemler kullanıldı (gri seviyede ahşap masa ile fiş ayrılamadı). Sonra kontur bulma ve perspektif dönüşümü ile belge düzleştiriliyor, gölge temizleme ve adaptive threshold ile ön işlenip Tesseract ile okunuyor. Bilgiler regex ile çıkarılıyor.

Düzleştirilen belgenin boy/en oranına bakılarak fiş mi fatura mı olduğu anlaşılıyor (fiş uzun ve dar, fatura A4 oranında). Fişte ve faturada OCR farklı modda çalışıyor ve farklı anahtar kelimeler aranıyor.

## Kurulum

    pip install -r requirements.txt

Tesseract'ın Türkçe dil paketiyle kurulu olması gerekiyor (Windows için UB Mannheim sürümü).

## Kullanım

    python src/scanner.py data/raw/fis_01.jpeg   # belgeyi bulup düzleştirme
    python src/ocr.py data/raw/fis_01.jpeg       # ön işleme yöntemlerini karşılaştırma
    python src/toplu_isle.py                     # data/raw'daki fiş ve faturaları Excel'e ekleme
    python src/kamera.py 1                       # kamerayla canlı okuma

`data/raw` klasörüne jpg/png fotoğraflar ve PDF faturalar konabilir. Daha önce eklenmiş dosyalar tekrar okunmuyor, aynı belge ikinci kez eklenmiyor.

Kamerada fiş net ve sabit tutulunca otomatik okunuyor. SPACE elle okur, M maskeyi gösterir, Q çıkar.

## Notlar

- Fiş ve fatura dosyaları kişisel bilgi içerdiği için repoya eklenmedi.
- Belge beyaz zemin üzerindeyse iyi ayrılamıyor, ahşap ya da koyu zemin gerekiyor.
- Buruşuk fişlerde ve düşük çözünürlüklü kameralarda OCR hataları artıyor.
- Kamerada A4 fatura kadraja girince yazılar küçük kalıyor, faturalar için PDF ya da yüksek çözünürlüklü fotoğraf daha iyi sonuç veriyor.
- Şimdilik e-Arşiv fatura ve fişleri ile yazar kasa fişleri destekleniyor.
