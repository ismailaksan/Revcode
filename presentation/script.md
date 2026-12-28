# Revcode v2.1 — Sunum Konuşma Metni & Zamanlama Rehberi (5 Dakika Slayt + 3–4 Dakika Canlı Demo)

Toplam Sunum Süresi: **8–9 Dakika**  
- **Slaytlar (1–7):** ~4 dk 40 sn  
- **Canlı Demo (`http://localhost:8000`):** ~3 dk 00 sn  
- **Kapanış & Sorular (Slayt 8):** ~0 dk 20 sn + Soru-Cevap

---

## Slayt 1 — Kapak: Revcode v2.1 (0:25)
> "Merhaba, bugün sizlere yazılım ekiplerinin hata riskini kod yayına çıkmadan önce tespit etmesini sağlayan, çok dilli ve Git geçmişi duyarlı **Revcode** platformunu tanıtacağım. Yaklaşık 5 dakikada mimariyi, diller arası kalibrasyon yaklaşımımızı ve gerçek NASA verisiyle elde ettiğimiz sonuçları özetleyip kalan sürede doğrudan canlı uygulama üzerinde çok dilli bir projeyi ve gerçek Git deposunu tarayacağız."

## Slayt 2 — Problem: Kör İnceleme, Çok Dilli Yanlılık ve Kara Kutu Risk (0:40)
> "Modern yazılım projelerinde birden fazla programlama dili bir arada kullanılırken test ve kod inceleme zamanı sabit kalıyor. Ekipler üç temel sorun yaşıyor: Birincisi, yüzlerce dosya ve yoğun Git değişimi içinde hangi dosyanın hata çıkaracağını bilmeden körlemesine inceleme yapıyorlar. İkincisi, sabit kurallar hem 21 metriğin etkileşimini kaçırıyor hem de C++ ve Java gibi uzun söz dizimli dilleri Python ve TypeScript karşısında sırf şablon satırları yüzünden haksız yere cezalandırıyor. Üçüncüsü ise kara kutu modeller sadece bir risk yüzdesi verip nedenini açıklamıyor."

## Slayt 3 — Çözüm & Mimari: Kaynak Kod ve Git'ten Aksiyona 4 Katman (0:50)
> "Revcode bu süreci dört katmanlı bir ürün mimarisiyle çözüyor. Kullanıcı 12'den fazla dilde kaynak kodu ve ZIP arşivini, doğrudan bir GitHub URL'sini ya da yerel Git klasörünü veya hazır metrik CSV tablosunu sisteme verebiliyor. Arka planda Radon, Lizard ve Pygments ile 21 McCabe ve Halstead metriği çıkarılıyor, dil yoğunluk katsayılarıyla kalibre ediliyor ve `git log` üzerinden commit, yazar ve churn geçmişiyle birleştiriliyor. Sonuçlar React arayüzünde SHAP açıklamaları, canlı What-If simülatörü ve tek tıkla indirilen **Eşik Üstü QA CSV** listesi olarak sunuluyor."

## Slayt 4 — Veri, Model Gücü ve Dil Kalibrasyonu: 11.255 NASA Modülü (0:50)
> "Çekirdek modeli OpenML üzerindeki 4 gerçek NASA yazılım külliyatıyla eğittik: JM1, KC1, PC1 ve KC2. Ham 14.625 kayıttaki mükerrer satırları temizleyerek veri sızıntısını önledik ve 11.255 tekil gerçek modül elde ettik. Sızıntısız 5-katlı SMOTE çapraz doğrulamasında Random Forest, 0.711 ROC-AUC ve rastgele bazın yaklaşık iki katı olan 0.429 PR-AUC ile şampiyon oldu. Diller arası uzunluk farkını dengelemek için de Capers Jones ve Rosetta Code literatüründeki oranları yumuşatılmış karekök ölçeğiyle boyut ve hacim metriklerine uygularken, döngüsel akış karmaşıklığını koruduk."

## Slayt 5 — Efor Odaklı Kazanım: Top %20 ile %40.5 Hata Yakalama (0:45)
> "Yazılım kalitesinde asıl soru kısıtlı QA bütçesiyle kaç hatayı önceden yakaladığımızdır. Kümülatif yakalama eğrimiz şunu gösteriyor: Modülleri Revcode risk sırasına dizip yalnızca **en riskli %20'lik dilimi** incelediğimizde, **toplam hataların %40.5'ini** yakalıyoruz. Bu, rastgele incelemeye kıyasla **2.03 kat (Lift)** daha verimli bir test süreci demek."

## Slayt 6 — Açıklanabilirlik, Git Hotspot ve Canlı What-If (0:50)
> "Revcode her modül için statik ML skorunu, Git süreç hotspot metriklerini ve TreeSHAP kök neden katkılarını şeffaf biçimde ayırıyor. Ardından **What-If Refactoring Simülatörü** devreye giriyor: Örneğin `legacy_report_sync.py` dosyasında karmaşıklık ve boyut metriklerini temiz modül ortancasına çektiğimizde, hata riskinin **%58.9'dan %37.0'a** indiğini daha tek satır kod değiştirmeden test edebiliyoruz. Ayrıca ekip, aktif karar eşiğinin üstünde kalan dosyaları `Eşik Üstü` etiketiyle tek tıkla ayrı bir QA CSV listesi olarak indirebiliyor."

## Slayt 7 — Canlı Demo Sahnesi (0:20 + 3:00 Canlı Demo)
> "Şimdi çalışan Revcode uygulamasını açalım. Sırasıyla: 5 farklı dil içeren örnek projeyi ve kendi gerçek Git depomuzu tarayacağız, dil normalizasyonunu canlı açıp kapatarak etkisini göreceğiz, Git Hotspot ve SHAP kök nedenine bakıp What-If ile riski düşüreceğiz ve son olarak Eşik Üstü QA CSV indirme ile Stüdyo ekranını göstereceğim."
> **[Tarayıcı sekmesine geç → `http://localhost:8000`]**

## Slayt 8 — Kapanış & Yol Haritası (0:20)
> "Özetle Revcode; 12'den fazla dili adil biçimde tarayan, Git süreç geçmişini statik ML riskiyle birleştiren, SHAP ile şeffaf açıklamalar sunan ve QA bütçesini 2 kattan fazla verimli kullanan bir kod risk zekâsı platformu. Sonraki aşamada çok dilli etiketli eğitim külliyatı, CI/CD Pull Request kalite kapısı ve zaman serisi risk izleme eklemeyi hedefliyoruz. Dinlediğiniz için teşekkür ederim, sorularınızı alabilirim."
