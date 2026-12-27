# Revcode — Sunum Konuşma Metni & Zamanlama Rehberi (5 Dakika Slayt + 3–4 Dakika Canlı Demo)

Toplam Sunum Süresi: **8–9 Dakika**  
- **Slaytlar (1–7):** ~4 dk 40 sn  
- **Canlı Demo (`http://localhost:8000`):** ~3 dk 00 sn  
- **Kapanış & Sorular (Slayt 8):** ~0 dk 20 sn + Soru-Cevap

---

## Slayt 1 — Kapak: Revcode (0:25)
> "Merhaba, bugün sizlere yazılım ekiplerinin hata riskini kod yayına çıkmadan önce görmesini sağlayan **Revcode** platformunu tanıtacağım. Yaklaşık 5 dakikada mimariyi ve model sonuçlarını özetleyip kalan sürede doğrudan canlı uygulama üzerinde bir Python projesini tarayacağız."

## Slayt 2 — Problem: Kör Kod İnceleme ve Kara Kutu Risk (0:40)
> "Modern yazılım projelerinde kod tabanı hızla büyürken test ve kod inceleme (QA) zamanı sabit kalıyor. Ekipler üç temel sorunla karşılaşıyor: Birincisi, hangi dosyanın bug çıkaracağını bilmeden körlemesine inceleme yapmak zorunda kalıyorlar. İkincisi, sabit `if/else` kuralları her projede aynı sonucu vermiyor. Üçüncüsü ise klasik yapay zeka modelleri sadece bir risk yüzdesi verip nedenini açıklamıyor."

## Slayt 3 — Çözüm & Mimari: Kaynak Koddan Açıklanabilir Riske 4 Katman (0:50)
> "Revcode bu süreci uçtan uca bir ürün mimarisiyle çözüyor. Kullanıcı ister doğrudan `.py` dosyalarını veya `.zip` proje arşivini, ister hazır metrik CSV tablosunu yüklüyor. Arka planda FastAPI servisimiz Python AST ve Radon ile 21 adet dilden bağımsız McCabe ve Halstead metriğini çıkarıyor. Bu metrikler, gerçek NASA verileriyle önceden eğitilmiş çekirdek modelden geçiyor; sonuçlar React arayüzünde SHAP açıklamaları ve canlı What-If simülatörüyle sunuluyor."

## Slayt 4 — Veri & Model Gücü: 11.255 Gerçek NASA Modülü (0:50)
> "Modeli sentetik veriyle değil, OpenML üzerinden 4 gerçek NASA yazılım külliyatıyla eğittik: JM1, KC1, PC1 ve KC2. Ham 14.625 kayıttaki mükerrer satırları temizleyerek veri sızıntısını önledik ve 11.255 tekil gerçek modül elde ettik. Dengesiz hata oranını (%22) SMOTE ve StandardScaler içeren sızıntısız 5-katlı çapraz doğrulama hattıyla yönettik. Üç algoritma içinde Random Forest, 0.711 ROC-AUC ve 0.429 PR-AUC ile lider oldu."

## Slayt 5 — Efor Odaklı Kazanım: Top %20 ile %40.5 Hata Yakalama (0:45)
> "Yazılım mühendisliğinde asıl soru 'Modelin doğruluğu kaç?' değil, 'Kısıtlı QA bütçesiyle kaç hatayı önceden yakalarız?' sorusudur. Efor odaklı kümülatif yakalama eğrimiz şunu kanıtlıyor: Modülleri Revcode risk sırasına dizip yalnızca **en riskli %20'lik kısmı** incelediğimizde, **toplam hataların %40.5'ini** yakalıyoruz. Bu, rastgele incelemeye kıyasla **2.03 kat (Lift)** daha verimli bir test süreci demek."

## Slayt 6 — Açıklanabilirlik: SHAP + Canlı What-If Refactoring (0:50)
> "Bir geliştiriciye sadece 'Bu dosya %58.9 riskli' demek yetmez. Revcode her dosya için **SHAP** ile hangi metriğin riski ne kadar artırdığını gösteriyor. Ardından **What-If Refactoring Simülatörü** devreye giriyor: Ekranda gördüğünüz `legacy_report_sync.py` dosyasında döngüsel karmaşıklığı ve satır sayısını temiz modül ortancasına çektiğimizde, hata riskinin anlık olarak **%58.9'dan %37.0'a — yani 21.9 puan** düştüğünü daha tek satır kod değiştirmeden simüle edebiliyoruz."

## Slayt 7 — Canlı Demo Sahnesi (0:20 + 3:00 Canlı Demo)
> "Şimdi teoriden pratiğe geçelim ve çalışan Revcode uygulamasını açalım. Sırasıyla: 6 dosyalık bir Python projesini tarayacağız, en riskli modülün SHAP kök nedenine bakacağız, What-If ile riski düşüreceğiz ve son olarak Stüdyo sekmesinde ekiplerin kendi verileriyle modeli nasıl özelleştirebildiğini göstereceğim."
> **[Tarayıcı sekmesine geç → `http://localhost:8000`]**

## Slayt 8 — Kapanış & Yol Haritası (0:20)
> "Özetle Revcode; gerçek NASA verisiyle hazır çalışan, kararlarını SHAP ile açıklayan ve QA bütçesini 2 kattan fazla verimli kullanan bir kod risk zekâsı platformu. Sonraki aşamada GitHub repo geçmişi (code churn), çoklu dil desteği ve Pull Request botu eklemeyi hedefliyoruz. Dinlediğiniz için teşekkür ederim, sorularınızı alabilirim."
