# Ortak müşteri sayısını tahmin etme

Bu ders projesi, bir banka ile bir e-ticaret firmasının ortak **tekil telefon numarası** sayısını PSI-Cardinality ve diferansiyel gizlilik (DP) ile tahmin etmesini canlandırır. İki rol de aynı Python sürecinde çalışır. Yalnızca sentetik veri kullanın.

## Çalıştırma

Proje klasöründe aşağıdaki komutları çalıştırın. Demo ve testler Python 3.13 ile sınandı. İkisi de standart kütüphaneyle çalışır.

```powershell
python -m unittest -v
python demo.py
```

Grafikleri yeniden üretmek için önce `python -m pip install matplotlib` komutuyla Matplotlib'i kurun. Demo çalışırken iki PNG dosyasını yeniler. `demo_ciktisi.txt` ve `Rapor.docx` kayıtlı örnek çalıştırmaya aittir ve otomatik güncellenmez.

## Demoda nelere bakmalı?

1. **Hash paylaşımı.** Banka eşleşen satırları kendi listesinde görebilir. Deneyde yalnızca iki sentetik listenin kayıtları karşılaştırılır.
2. **PSI-Cardinality ve DP.** 1.000 ve 800 tekil numaranın 240'ı ortaktır. Her tarafın tahminine diğerinin gürültüsü eklenir. Aynı verilerle sonraki çalıştırmada sonuçlar değişebilir. Ham tahmin küçük kümelerde negatif de çıkabilir.
3. **Fark deneyi.** Firma listesi sabitken banka kendi sorgusuna bir kayıt ekler. Kesin sayımların farkı üyeliği gösterir. Gürültülü iki sorgu ayrı ayrı bütçe harcar.
4. **Tekrar ve bütçe.** Tablodaki tekrarlar bütçe uygulanmayan istatistiksel benzetimlerdir. Ayrı bütçe deneyinde ε = 0,1 ve δ = 10⁻⁶ maliyetli beş yanıt verilir. Altıncı sorgu reddedilir.

## Kodun sınırları

- `psi.calistir` iki sonucu ve üç listenin uzunluklarını simülatöre döndürür. Tarafların her biri yalnızca kendi sonucunu almalıdır. Ara mesajlarla iki sonucu birlikte kaydetmeyin.
- DP ile çalışırken `epsilon` ve `butceler` verin. Aynı veri için aynı `Butce` nesnelerini yeniden kullanın. Yeni bir nesne oluşturmak veya programı yeniden başlatmak bütçeyi sıfırlar. `epsilon=None` yalnızca gürültüsüz karşılaştırma içindir.
- Sayımın duyarlılığı, tekilleştirilmiş ve boyutu aynı kalan iki küme arasında bir numara değişimi için 1'dir. Liste boyutları gizlenmez. Bir kişiye birden fazla hat düşmesi, kişi başına korumayı değiştirir.
- Testler sayım ve gürültü mekanizmasını sınar. Bu prototipin tam protokol güvenliği kanıtlanmamıştır. Gerçek müşteri verisiyle kullanılmamalıdır.
