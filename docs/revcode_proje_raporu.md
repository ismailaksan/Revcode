# Revcode: Yazılım Hata Tahmin ve Kod Risk Analitiği Sistemi

**Yazılım Mühendisliği Proje Dokümanı**

**Proje Adı:** Revcode
**Sürüm:** 1.0
**Hazırlanma Tarihi:** Aralık 2026
**Çalışma Alanı:** Yazılım Analitiği ve Makine Öğrenmesi Destekli Kalite Güvencesi

---

## 1. Proje Tanıtımı

### 1.1 Projenin Adı

Bu proje kapsamında geliştirilen yazılımın adı **Revcode** olarak belirlenmiştir. Revcode, kaynak kod dosyalarından ve statik kod metriklerinden yararlanarak yazılım modüllerindeki hata olasılığını tahmin eden, tahmin gerekçelerini açıklayan ve test kaynaklarının önceliklendirilmesini sağlayan web tabanlı bir yazılım analitiği platformudur.

### 1.2 Problem Tanımı

Yazılım projeleri büyüdükçe kod tabanındaki her modülü aynı derinlikte incelemek ve test etmek pratikte mümkün olmaz. Sınırlı geliştirme takvimi içinde tüm dosyalara eşit test süresi ayırmak, yüksek risk taşıyan karmaşık modüllerin gözden kaçmasına yol açar. Üretim ortamına sızan bir hatanın düzeltme maliyeti, kod inceleme aşamasında yakalanan bir hataya kıyasla çok daha yüksektir.

Geleneksel statik analiz araçları sözdizimi ihlallerini ve sabit eşik değerlerini kontrol eder. Örneğin döngüsel karmaşıklığı 10 değerini aşan fonksiyonları uyarı listesine ekler. Ancak tek bir metriğe dayanan katı kurallar, satır sayısı, kontrol akışı dallanması ve operatör çeşitliliği arasındaki doğrusal olmayan etkileşimleri yakalayamaz. Bu durum, ekiplerin çok sayıda yanlış alarm arasında gerçek riski ayırt edememesine neden olur.

Literatürdeki makine öğrenmesi tabanlı hata tahmin yaklaşımları bu sorunu çözmeyi hedefler. Ne var ki akademik çalışmaların çoğu yalnızca çevrimdışı deney betiklerinden ibarettir. Son kullanıcının kendi Python kaynak kodunu ya da metrik dosyasını yükleyip doğrudan risk tahmini alabileceği, tahminin hangi kod metriklerinden kaynaklandığını görebileceği ve yeniden düzenleme senaryolarını önceden sınayabileceği bütünleşik araçlar sınırlıdır.

### 1.3 Projenin Amacı

Revcode, yazılım geliştirme ve kalite güvence ekiplerinin kod inceleme ile test eforunu veriye dayalı biçimde yönlendirmesini amaçlar. Sistem dört temel hedef üzerine kurulmuştur:

1. **Hazır tahmin motoruyla anlık kullanım:** Kullanıcıyı önce eğitim verisi bulma ve model eğitme yükünden kurtararak, gerçek NASA PROMISE projeleri üzerinde önceden eğitilmiş bir çekirdek modelle doğrudan risk tahmini sunmak.
2. **Çift girişli analiz esnekliği:** Hem doğrudan `.py` veya `.zip` biçimindeki Python projelerini statik kod analiziyle taramak hem de mevcut yazılım metriklerini içeren CSV dosyalarını toplu olarak puanlamak.
3. **Efor odaklı karar desteği ve açıklanabilirlik:** Modülleri risk olasılığına göre sıralamak, belirli bir test bütçesiyle toplam hataların yüzde kaçının yakalanabileceğini ölçmek ve her tahminin ardındaki etkenleri SHAP katkılarıyla şeffaf biçimde göstermek.
4. **Etkileşimli yeniden düzenleme simülasyonu:** Geliştiricinin bir modüldeki karmaşıklık veya satır sayısı metriklerini azaltması durumunda hata riskinin ne ölçüde düşeceğini gerçek zamanlı What-If simülatörüyle hesaplamak.

### 1.4 Hedef Kullanıcılar

Revcode üç temel kullanıcı profilinin iş akışlarına göre tasarlanmıştır:

- **Yazılım Geliştiriciler:** Kod birleştirme isteği öncesinde kendi yazdıkları veya devraldıkları Python modüllerini tarayarak hangi dosyaların yapısal olarak kırılgan olduğunu görür ve yeniden düzenleme önceliklerini belirler.
- **Kalite Güvence ve Test Mühendisleri:** Sürüm öncesi kısıtlı test zamanını en riskli modüllere odaklamak için öncelik sıralı listeyi inceler, karar eşiğini ekibin yanlış negatif toleransına göre ayarlar ve QA öncelik listesini CSV olarak dışa aktarır.
- **Teknik Liderler ve ML Destekli Kalite Yöneticileri:** Modelin çapraz doğrulama başarımını, efor odaklı yakalama eğrisini ve global risk etkenlerini izler; ihtiyaç halinde kurumun kendi geçmiş hata kayıtlarıyla Stüdyo sekmesinden özel bir tahmin motoru eğitir.

### 1.5 Projenin Kapsamı

Proje uçtan uca çalışan tam yığın bir web uygulaması olarak geliştirilmiştir. Arka uçta FastAPI tabanlı REST API ve makine öğrenmesi çekirdeği, ön yüzde ise React ile TypeScript tabanlı tek sayfa uygulaması yer alır.

Sistem kapsamında yer alan temel bileşenler şunlardır:

- NASA PROMISE derlemindeki JM1, KC1, PC1 ve KC2 veri setlerinin OpenML üzerinden indirilip tekilleştirilmesiyle eğitilmiş ön eğitimli tahmin paketi.
- Radon soyut sözdizimi ağacı analizörüyle Python kaynak dosyalarından ve ZIP arşivlerinden 21 statik kod metriği çıkaran tarayıcı modülü.
- Eksik değerleri, sonsuz değerleri ve kolon adı farklılıklarını otomatik temizleyen CSV yükleme ve hizalama katmanı.
- Logistic Regression, Random Forest ve XGBoost algoritmalarını 5 katlı StratifiedKFold ve SMOTE dengesizlik giderme hattıyla kıyaslayan modelleme çekirdeği.
- Global ve yerel SHAP açıklamalarıyla birlikte çalışan etkileşimli What-If risk simülatörü.
- Karar eşiği kaydırıcısı, hata matrisi, yanlış negatif ile yanlış pozitif denge grafiği ve efor odaklı kümülatif yakalama eğrisi.
- Kullanıcının kendi etiketli CSV verisiyle özel şemalı model eğitebildiği Revcode Stüdyo modülü.

Kullanıcı kimlik doğrulaması, kalıcı ilişkisel veritabanı yönetimi, CI/CD depolarına otomatik webhook bağlantısı ve C, C++ veya Java dilleri için doğrudan kaynak kod ayrıştırma özellikleri ilk sürüm kapsamının dışında bırakılmıştır. Bu başlıklar gelecek geliştirme planında ele alınmıştır.

---

## 2. Gereksinim Analizi

### 2.1 Fonksiyonel Gereksinimler

Sistemin yerine getirmesi gereken işlevsel gereksinimler aşağıda kimlik numaralarıyla listelenmiştir:

| Kod | Kategori | Gereksinim Tanımı |
| :--- | :--- | :--- |
| FR-01 | Kod Analizi | Sistem, tekli veya çoklu `.py` dosyaları ile `.zip` biçimindeki Python proje arşivlerini kabul etmeli ve Radon kullanarak 21 statik kod metriğini otomatik çıkarmalıdır. |
| FR-02 | Metrik CSV Analizi | Sistem, NASA PROMISE şemasıyla uyumlu veya kısmi metrik sütunları içeren CSV dosyalarını yüklemeli, kolon adı varyasyonlarını eşlemeli ve eksik isteğe bağlı sütunları eğitim medyanlarıyla doldurmalıdır. |
| FR-03 | Veri Temizleme | Sistem, CSV dosyalarındaki `?`, `NaN`, boş metin ve sonsuz değerleri otomatik tespit edip temizlemeli, sayısal tip dönüşümünü hatasız tamamlamalıdır. |
| FR-04 | Ön Eğitimli Tahmin | Sistem, açılışta önceden eğitilmiş NASA PROMISE çekirdek modelini belleğe yüklemeli ve kullanıcıdan eğitim beklemeden anında modül risk puanlaması yapmalıdır. |
| FR-05 | Hızlı Demo | Sistem, harici dosya hazırlamadan platformun denenebilmesi için yerleşik 6 modüllü örnek Python projesini ve 320 modüllü örnek metrik CSV verisini tek tıkla analiz edebilmelidir. |
| FR-06 | Modül Risk Paneli | Sistem, analiz edilen tüm modülleri tahmin edilen hata olasılığına göre büyükten küçüğe sıralamalı, Yüksek, Orta ve Düşük risk etiketleriyle sınıflandırmalı ve arama ya da seviye filtresi sunmalıdır. |
| FR-07 | QA Dışa Aktarma | Sistem, sıralanmış modül risk listesini aktif karar eşiği ve tüm metrik değerleriyle birlikte UTF-8 BOM uyumlu CSV dosyası olarak indirebilmelidir. |
| FR-08 | Açıklanabilirlik | Sistem, aktif model için global özellik önem sıralamasını ve kullanıcının seçtiği herhangi bir modül için yerel SHAP katkı değerlerini hesaplayıp görselleştirmelidir. |
| FR-09 | What-If Simülasyonu | Sistem, seçilen modülün en etkili 5 metriğini etkileşimli kaydırıcılarla değiştirerek yeni hata olasılığını ve risk düşüş farkını anlık hesaplamalıdır. |
| FR-10 | Eşik ve Efor Analizi | Sistem, 0.05 ile 0.95 aralığında karar eşiği ayarına izin vermeli; hata matrisini, yanlış negatif ve yanlış pozitif sayılarını ve en riskli yüzde 10, 20, 30 dilimlerinin hata yakalama oranlarını güncellemelidir. |
| FR-11 | Stüdyo Özel Eğitimi | Sistem, etiketli bir CSV dosyasından hedef ve özellik sütunlarının seçilmesine, SMOTE veya sınıf ağırlığı stratejisinin belirlenmesine ve 3 model ailesinin çapraz doğrulamayla eğitilip aktif motor olarak atanmasına olanak tanımalıdır. |
| FR-12 | Güvenli Motor Geri Dönüşü | Özel şemalı bir model aktifken Python kaynak kodu tarandığında sistem şema uyumsuzluğunu algılamalı, otomatik olarak NASA çekirdek motoruna geri dönmeli ve kullanıcıyı bilgilendirmelidir. |

### 2.2 Fonksiyonel Olmayan Gereksinimler

Sistemin kalite, güvenlik, başarım ve bakım niteliklerini belirleyen fonksiyonel olmayan gereksinimler şunlardır:

| Kod | Nitelik | Gereksinim Tanımı |
| :--- | :--- | :--- |
| NFR-01 | Başarım | Ön eğitimli çekirdek paketi 6.06 MB boyutunda kalmalı, sunucu başlangıcında belleğe alınmalı ve 6 dosyalık Python projesi taraması ile tekil What-If istekleri 1 saniyenin altında yanıt vermelidir. |
| NFR-02 | Veri Sızıntısı Önleme | Tüm model eğitimlerinde ölçeklendirme ve SMOTE örnek üretimi yalnızca `imblearn.pipeline.Pipeline` içinde ve her çapraz doğrulama katının eğitim bölümü üzerinde çalışmalıdır. |
| NFR-03 | Arşiv Güvenliği | ZIP tarayıcı modülü, zip-bomb saldırılarına ve bellek taşmasına karşı dosya sayısını en fazla 120 Python dosyasıyla, toplam açılmış boyutu ise 15 MB ile sınırlandırmalıdır. |
| NFR-04 | Kullanılabilirlik | Arayüz tamamen Türkçe olmalı, beyaz ve sade bir renk paleti üzerinde yüksek kontrastlı okunabilir tipografi ve kademeli gezinme sunmalıdır. |
| NFR-05 | Modülerlik | Makine öğrenmesi çekirdeği, HTTP API katmanı ve React kullanıcı arayüzü birbirinden ayrılmış modüller halinde geliştirilmeli; API yanıtları Pydantic şemalarıyla doğrulanmalıdır. |
| NFR-06 | Hata Dayanıklılığı | Sözdizimi bozuk Python dosyaları tüm proje taramasını durdurmamalı; bu dosyalar atlananlar listesine eklenerek geçerli dosyaların puanlanması tamamlanmalıdır. |
| NFR-07 | Taşınabilirlik | Uygulama Python 3.10 ve üzeri ortamlarda, Node.js ile derlenen statik ön yüz dosyaları tek bir Uvicorn sunucusu üzerinden sunulacak biçimde çalışabilmelidir. |

### 2.3 Kullanıcı Hikâyeleri

Aşağıdaki dört kullanıcı hikâyesi, Revcode içinde doğrudan uygulanan ve test edilen gerçek iş akışlarına dayanmaktadır.

**US-01: Python Projesi Risk Taraması**
Bir yazılım geliştirici olarak, üzerinde çalıştığım Python dosyalarını veya proje ZIP arşivini sisteme yüklemek istiyorum; böylece kod incelemesi öncesinde hangi modüllerin yüksek hata riski taşıdığını hızla görebilirim.

**US-02: Modül Bazlı SHAP Açıklaması ve What-If Simülasyonu**
Bir yazılım geliştirici olarak, yüksek riskli çıkan bir modülün neden bu skoru aldığını metrik bazında görmek ve karmaşıklığı düşürdüğümde riskin ne kadar azalacağını önceden denemek istiyorum; böylece yeniden düzenleme eforumu gerçekten etki yaratacak değişikliklere yönlendirebilirim.

**US-03: Karar Eşiği Kalibrasyonu ve QA Öncelik Listesi Dışa Aktarma**
Bir kalite güvence mühendisi olarak, karar eşiğini ekibimizin yanlış negatif toleransına göre ayarlamak, kısıtlı test bütçesiyle hataların yüzde kaçını yakalayacağımızı görmek ve önceliklendirilmiş modül listesini CSV olarak indirmek istiyorum; böylece test planını somut verilere dayandırabilirim.

**US-04: Kuruma Özel Veri Setiyle Model Eğitimi**
Bir teknik lider olarak, kendi projemize ait geçmiş metrik ve hata kayıtlarını Stüdyo ekranından yükleyip hedef sütunu seçerek yeni bir tahmin motoru eğitmek istiyorum; böylece genel NASA modeline ek olarak kendi kod tabanımıza özel bir modelle analiz yapabilirim.

### 2.4 Kullanıcı Hikâyelerine Ait Kabul Kriterleri

Her kullanıcı hikâyesi için doğrulanabilir kabul kriterleri aşağıda tanımlanmıştır:

**US-01 Kabul Kriterleri:**
- Kullanıcı en az bir `.py` dosyası veya geçerli bir `.zip` arşivi yüklediğinde sistem her geçerli dosya için 21 PROMISE metriğini çıkarır ve modülleri risk olasılığına göre azalan sırada listeler.
- Arşiv içinde `__pycache__` dizini veya sözdizimi hatalı `.py` dosyası varsa bunlar taramayı çökertmeden atlanır ve atlanan dosya listesi kullanıcıya raporlanır.
- Geçersiz veya bozuk bir ZIP akışı gönderildiğinde API `400` hata koduyla açıklayıcı Türkçe mesaj döndürür.

**US-02 Kabul Kriterleri:**
- Modül listesinden bir kayıt seçildiğinde sistem o modüle ait yerel SHAP katkılarını büyüklüğüne göre sıralı biçimde gösterir ve her metriğin riski artırıcı ya da azaltıcı yönünü belirtir.
- What-If paneli, seçilen modül için en fazla 5 değiştirilebilir metrik kaydırıcısı ve temiz modül medyan hedefini sunar.
- Kullanıcı kaydırıcı değerlerini düşürdüğünde API `POST /api/workspace/what-if` üzerinden yeni risk yüzdesini, mutlak puan değişimini ve yeni risk seviyesini anında döndürür.

**US-03 Kabul Kriterleri:**
- Kullanıcı karar eşiğini 0.05 ile 0.95 arasında değiştirdiğinde hata matrisi değerleri, Precision, Recall ve F1-Score metrikleri ile yanlış negatif ve yanlış pozitif sayıları güncellenir.
- Efor odaklı analiz grafiği, en riskli yüzde 10, yüzde 20 ve yüzde 30 dilimlerindeki kümülatif hata yakalama yüzdelerini ve rastgele seçime göre kaldıraç katsayısını gösterir.
- QA CSV dışa aktarma butonu tıklandığında indirilen dosya öncelik sırası, modül kimliği, risk yüzdesi, risk seviyesi ve tüm metrik sütunlarını içerir.

**US-04 Kabul Kriterleri:**
- Stüdyo ekranına etiketli CSV yüklendiğinde sistem hedef sütunu ve sayısal özellik sütunlarını otomatik önerir, ancak kullanıcının seçimi değiştirmesine izin verir.
- Eğitim başlatıldığında Logistic Regression, Random Forest ve XGBoost modelleri seçilen kat sayısıyla StratifiedKFold üzerinden eğitilir ve en yüksek PR-AUC değerine sahip model şampiyon seçilir.
- Özel şemalı model aktifken Python kodu tarandığında sistem NASA çekirdek motoruna güvenli geri dönüş yapar ve arayüzde geri dönüş uyarısı gösterir.

### 2.5 Gereksinim Önceliklendirmesi

Gereksinimler MoSCoW yöntemiyle önceliklendirilmiştir:

| Öncelik | Kapsam | İlgili Gereksinimler |
| :--- | :--- | :--- |
| Must Have | Sistemin temel değerini oluşturan ve olmadan ürünün çalışmayacağı zorunlu işlevler | FR-01, FR-02, FR-03, FR-04, FR-06, FR-08, FR-10, NFR-02, NFR-05 |
| Should Have | Kullanılabilirliği, eylem odaklılığı ve gerçek proje entegrasyonunu güçlendiren özellikler | FR-05, FR-07, FR-09, FR-12, NFR-01, NFR-03, NFR-04, NFR-06 |
| Could Have | İleri düzey kullanıcılar için esneklik katan ikincil yetenekler | FR-11, NFR-07 |
| Won't Have | İlk sürümde bilinçli olarak dışarıda bırakılan ve sonraki fazlara aktarılan özellikler | Kullanıcı oturumu yönetimi, PostgreSQL kalıcı geçmiş, GitHub Webhook entegrasyonu, çoklu dil AST ayrıştırma |

---

## 3. Yazılım Tasarımı

### 3.1 Yazılım Mimarisi

Revcode, sorumlulukların net biçimde ayrıldığı dört katmanlı bir mimari izler. Sunum katmanı, HTTP API katmanı, makine öğrenmesi iş mantığı katmanı ve kalıcılık katmanı birbirine gevşek bağlıdır. Bu yapı sayesinde makine öğrenmesi çekirdeği doğrudan Python birim testleriyle sınanabilir, ön yüz ise yalnızca JSON sözleşmesine bağımlı kalarak bağımsız geliştirilebilir.

İstemci tarafında React 19 ile oluşturulan tek sayfa uygulaması yer alır. Kullanıcı etkileşimleri REST API çağrılarına dönüştürülerek FastAPI sunucusuna iletilir. Üretim ve tek komutlu yerel çalışma kipinde FastAPI, `frontend/dist` altında derlenen statik React dosyalarını da doğrudan sunar; böylece uygulama tek bir port üzerinden erişilebilir hale gelir.

### 3.2 Kullanılan Teknolojiler

Projede kullanılan temel teknolojiler ve doğrulanmış sürümleri aşağıdaki tabloda özetlenmiştir:

| Katman | Teknoloji | Sürüm | Kullanım Amacı |
| :--- | :--- | :--- | :--- |
| Programlama Dili | Python | 3.13.11 | Arka uç API ve makine öğrenmesi çekirdeği |
| Web API Çatısı | FastAPI ve Uvicorn | 0.168.5 / 0.56.0 | REST endpoint katmanı ve ASGI sunucusu |
| Veri İşleme | pandas ve NumPy | 2.x | Tablo manipülasyonu, temizleme ve vektörel hesaplama |
| Makine Öğrenmesi | scikit-learn | 1.6.1 | Ön işleme, StratifiedKFold, Random Forest, Logistic Regression |
| Dengesizlik Yönetimi | imbalanced-learn | 0.13.0 | Veri sızıntısız SMOTE pipeline yapısı |
| Gradyan Artırma | XGBoost | 3.0.5 | Gradyan artırılmış karar ağaçları sınıflandırıcısı |
| Açıklanabilirlik | SHAP | 0.47.2 | Global ve yerel TreeSHAP ile LinearExplainer hesaplamaları |
| Statik Kod Analizi | Radon | 6.0.1 | Python AST tabanlı McCabe ve Halstead metrik çıkarımı |
| Ön Yüz Çatısı | React ve TypeScript | 19 / 5.7 | Tip güvenli tek sayfa kullanıcı arayüzü |
| Derleme ve Stil | Vite ve Tailwind CSS | 6 / 4 | Hızlı ön yüz derleme ve sade tasarım sistemi |
| Görselleştirme | Recharts ve Framer Motion | 2 / 12 | Etkileşimli analitik grafikler ve sayfa geçiş animasyonları |
| Test Çatısı | pytest | 8.4.2 | Birim ve FastAPI entegrasyon testleri |

### 3.3 Teknoloji Seçimlerinin Gerekçeleri

Projenin ilk prototip aşamasında hızlı deneme amacıyla Streamlit değerlendirilmiş, ancak portföy düzeyinde ürün deneyimi, esnek düzen kontrolü ve temiz REST API ayrımı sağlamak için FastAPI ile React mimarisine geçilmiştir. FastAPI, Pydantic şemalarıyla gelen istekleri otomatik doğruladığı ve açık API dokümantasyonu ürettiği için tercih edilmiştir.

Ön yüzde React ile TypeScript ikilisi seçilmiştir. Karmaşık SHAP katkıları, etkileşimli What-If kaydırıcıları ve eşik tabanlı grafiklerin tutarlı veri tipleriyle yönetilmesi TypeScript derleme denetimi sayesinde güvence altına alınmıştır. Tailwind CSS v4, ek stil dosyası şişkinliği yaratmadan beyaz ve yüksek kontrastlı kurumsal arayüz oluşturmayı kolaylaştırmıştır.

Makine öğrenmesi tarafında `imbalanced-learn` kütüphanesinin `Pipeline` sınıfı kritik bir tasarım kararıdır. Standart `scikit-learn` pipeline yapısı eğitim sırasında sentetik örnek üreten `SMOTE` adımını desteklemez. `ImbPipeline` kullanılması, sentetik örneklerin yalnızca eğitim katmanlarında üretilmesini sağlayarak doğrulama katlarına veri sızıntısını önler. Statik analiz için Radon kütüphanesi, Python'un yerleşik soyut sözdizimi ağacı üzerinden hem McCabe döngüsel karmaşıklığını hem de Halstead operatör ve operand metriklerini doğrudan hesaplayabildiği için seçilmiştir.

### 3.4 UML Kullanım Durumu Diyagramı

Sistemin üç ana aktörü ile temel kullanım durumları arasındaki ilişkiler Şekil 1'de gösterilmektedir. Modül Risk Paneli kullanım durumu, yerel SHAP açıklamasını zorunlu alt akış olarak içerir; What-If Refactoring Simülasyonu ise geliştiricinin isteğine bağlı olarak bu ekranı genişletir.

**Şekil 1:** Revcode UML Kullanım Durumu Diyagramı.

### 3.5 UML Bileşen Diyagramı

Sistemin dört katmanlı bileşen mimarisi ve modüller arası bağımlılık yönleri Şekil 2'de sunulmaktadır. Ön yüz bileşenleri doğrudan makine öğrenmesi modüllerine erişmez; tüm istekler `api/main.py` ve oturum durumunu yöneten `RevcodeStateStore` üzerinden akar.

**Şekil 2:** Revcode UML Bileşen Diyagramı.

### 3.6 UML Sıralama Diyagramı

Bir kullanıcının Python kaynak kodu yükleyip risk puanlarını alması, ardından riskli bir modülü seçerek yerel SHAP açıklaması ve canlı What-If simülasyonu çalıştırması sürecindeki nesne etkileşimleri Şekil 3'te adım adım gösterilmektedir.

**Şekil 3:** Revcode Kod Tarama, SHAP Açıklaması ve What-If Simülasyonu Sıralama Diyagramı.

### 3.7 Veri Modeli ve Kalıcılık Tasarımı

Revcode ağır bir ilişkisel veritabanı kurulumu gerektirmeden hızlı ve taşınabilir çalışacak biçimde iki seviyeli bir veri modeli kullanır:

1. **Disk Kalıcılığı:** Ön eğitimli NASA PROMISE çekirdek modeli `models/pretrained_defect_bundle.joblib` dosyasında serileştirilmiş bir `EngineBundle` nesnesi olarak saklanır. Bu paket eğitilmiş şampiyon pipeline nesnesini, tüm 3 modelin çapraz doğrulama sonuçlarını, out-of-fold tahmin olasılıklarını, özellik medyanlarını, referans veri örneklemini ve global SHAP özetini içerir. Aynı dizindeki `models/model_card.json` dosyası ise modelin insan tarafından okunabilir özet kartını tutar.
2. **Oturum İçi Çalışma Alanı:** Sunucu çalışırken `RevcodeStateStore` nesnesi aktif motor seçimini, karar eşiğini, QA inceleme bütçesini, geçici Stüdyo veri setini ve aktif analiz çalışma alanını bellekte tutar.

Çekirdek modelin kullandığı 21 sayısal öznitelik NASA PROMISE standardına uyar ve dört ana grupta toplanır:

| Metrik Grubu | Sütunlar | Ölçtüğü Yazılım Özelliği |
| :--- | :--- | :--- |
| McCabe Boyut ve Karmaşıklık | `loc`, `v(g)`, `ev(g)`, `iv(g)`, `branchCount` | Toplam satır, bağımsız kontrol akışı yolları, temel ve tasarım karmaşıklığı ile dal sayısı |
| Halstead Temel Sayımları | `uniq_Op`, `uniq_Opnd`, `total_Op`, `total_Opnd`, `n` | Tekil ve toplam operatör ile operand sayıları ve program uzunluğu |
| Halstead Türetilmiş Metrikler | `v`, `l`, `d`, `i`, `e`, `b`, `t` | Program hacmi, seviyesi, zorluk derecesi, zeka içeriği, geliştirme eforu, tahmini hata ve süre |
| Satır Dağılımı | `lOCode`, `lOComment`, `lOBlank`, `lOCodeAndComment` | Çalıştırılabilir kod, yorum, boş satır ve karma satır sayıları |

---

## 4. Uygulama Geliştirme

### 4.1 Geliştirme Ortamı

Uygulama Windows işletim sistemi üzerinde Python 3.13.11 sanal ortamı ve Node.js çalışma zamanı kullanılarak geliştirilmiştir. Arka uç bağımlılıkları `requirements.txt` dosyasında, ön yüz bağımlılıkları ise `frontend/package.json` dosyasında sabitlenmiştir. Yerel çalıştırma sırasında ön yüz `npm run build` komutuyla derlenip `frontend/dist` dizinine aktarılır; ardından `python -m uvicorn api.main:app --host 127.0.0.1 --port 8000` komutuyla hem API hem de kullanıcı arayüzü tek süreçte ayağa kaldırılır.

### 4.2 Proje Klasör Yapısı

Kod tabanı, eğitim betiklerini, çekirdek ML kütüphanesini, API katmanını, React ön yüzünü ve test paketini birbirinden ayıracak biçimde düzenlenmiştir:

```text
software_error_prediction_system/
├── api/
│   └── main.py                         # FastAPI 14 REST endpoint ve durum yöneticisi
├── src/
│   ├── data_loader.py                  # CSV temizleme, şema eşleme ve sentetik veri
│   ├── modeling.py                     # SMOTE pipeline, 5-katlı CV ve efor analizi
│   ├── explainability.py               # Global/Yerel SHAP ve What-If simülatörü
│   ├── code_analyzer.py                # Tek dosya Radon AST metrik çıkarıcı
│   ├── project_scanner.py              # Çoklu .py ve .zip tarayıcı, 6 modüllü demo
│   └── pretrained.py                   # EngineBundle paketi yükleme ve oluşturma
├── scripts/
│   ├── train_pretrained_model.py       # OpenML NASA PROMISE çevrimdışı eğitim betiği
│   └── generate_uml_diagrams.py        # Rapor UML diyagram üreticisi
├── models/
│   ├── pretrained_defect_bundle.joblib # Ön eğitimli çekirdek model paketi (6.06 MB)
│   └── model_card.json                 # Model kartı ve kıyaslama metrikleri
├── frontend/
│   ├── package.json                    # React 19, TypeScript, Tailwind CSS v4, Recharts
│   └── src/
│       ├── api.ts                      # Tiplenmiş REST istemci fonksiyonları
│       ├── types.ts                    # TypeScript arayüz tanımları
│       ├── App.tsx                     # Ana kabuk ve görünüm yönlendirmesi
│       └── components/
│           ├── Navbar.tsx              # Üst gezinme ve aktif motor göstergesi
│           ├── AnalyzeView.tsx         # Kod, ZIP ve CSV yükleme ekranı
│           ├── ModulesView.tsx         # Risk tablosu, yerel SHAP ve What-If paneli
│           ├── EngineView.tsx          # Kalibrasyon, hata matrisi ve efor grafiği
│           ├── StudioView.tsx          # Özel veriyle model eğitimi ekranı
│           └── RiskBadge.tsx           # Risk seviyesi rozet bileşeni
├── tests/
│   └── test_pipeline.py                # 9 birim ve API entegrasyon testi
└── requirements.txt                    # Python bağımlılık listesi
```

### 4.3 Temel Algoritmalar

#### Ön Eğitimli NASA PROMISE Çekirdek Modeli

Çekirdek model, OpenML platformunda barındırılan dört gerçek NASA yazılım projesi birleştirilerek çevrimdışı eğitilmiştir. Bu projeler JM1, KC1, PC1 ve KC2 veri setleridir. Ham derlem toplam 14.625 satırdan oluşur. Ancak Shepperd ve diğerlerinin 2013 çalışmasında da işaret ettiği üzere NASA veri setlerinde tekrar eden satırlar bulunur. Aynı satırların hem eğitim hem doğrulama katında yer almasını engellemek için 21 öznitelik üzerinde tam tekilleştirme uygulanmış ve veri seti 11.255 benzersiz modüle indirgenmiştir. Bu modüllerin 2.479 tanesi hatalı olup genel hata oranı yüzde 22.03 düzeyindedir.

| NASA Projesi | Yazılım Alanı ve Dil | Ham Satır | Temiz Satır | Hatalı Modül | Hata Oranı |
| :--- | :--- | :--- | :--- | :--- | :--- |
| JM1 | Gerçek Zamanlı Yer Kontrol ve Tahmin Sistemi, C | 10.885 | 8.824 | 2.007 | %22.74 |
| KC1 | Depolama ve Veri Yönetim Yazılımı, C++ | 2.109 | 1.192 | 315 | %26.43 |
| PC1 | Dünya Yörüngesi Uydu Uçuş Yazılımı, C | 1.109 | 948 | 70 | %7.38 |
| KC2 | Bilimsel Veri İşleme Alt Sistemi, C++ | 522 | 369 | 99 | %26.83 |

Tekilleştirilmiş 11.255 modül üzerinde `StandardScaler` ve `SMOTE` adımlarını içeren `ImbPipeline` ile 5 katlı StratifiedKFold çapraz doğrulama çalıştırılmıştır. Sınıf dengesizliği nedeniyle model seçim ölçütü olarak Accuracy yerine PR-AUC temel alınmıştır. Elde edilen çapraz doğrulama sonuçları aşağıdaki tabloda yer almaktadır:

| Model | PR-AUC | ROC-AUC | F1-Score | Recall | Precision | Accuracy |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| Random Forest | 0.4287 | 0.7107 | 0.4400 | 0.4433 | 0.4368 | 0.7515 |
| XGBoost | 0.4226 | 0.7003 | 0.3828 | 0.3223 | 0.4711 | 0.7710 |
| Logistic Regression | 0.4153 | 0.6959 | 0.4394 | 0.5224 | 0.3792 | 0.7064 |

Random Forest modeli 0.4287 PR-AUC ve 0.7107 ROC-AUC değerleriyle en dengeli sıralama başarımını göstermiş ve aktif şampiyon motor olarak paketlenmiştir. Varsayılan 0.50 karar eşiğinde out-of-fold hata matrisi 7.359 doğru negatif, 1.417 yanlış pozitif, 1.380 yanlış negatif ve 1.099 doğru pozitif olarak hesaplanmıştır.

#### Efor Odaklı Yakalama Analizi

Yazılım kalite güvencesinde yalnızca sınıflandırma doğruluğu yeterli değildir; önemli olan, incelenen ilk yüzde k modül içinde gerçek hataların ne kadarının yakalandığıdır. Revcode, modülleri tahmin edilen risk olasılığına göre büyükten küçüğe sıralar ve kümülatif yakalama eğrisini çıkarır. NASA çekirdek modeli out-of-fold tahminlerinde şu sonuçları vermektedir:

- En riskli yüzde 10'luk dilim incelendiğinde toplam hataların **yüzde 24.1** kadarı yakalanır.
- En riskli yüzde 20'lik dilim incelendiğinde toplam hataların **yüzde 40.5** kadarı yakalanır; bu değer rastgele incelemeye kıyasla **2.03x** kaldıraç sağlar.
- En riskli yüzde 30'luk dilim incelendiğinde toplam hataların **yüzde 53.4** kadarı yakalanır.

#### SHAP Açıklanabilirliği ve What-If Simülasyonu

Revcode, seçilen modelin türüne göre uygun SHAP açıklayıcısını otomatik belirler. Random Forest ve XGBoost için `TreeExplainer`, Logistic Regression için `LinearExplainer` kullanılır. NASA çekirdek modeli üzerinde hesaplanan global SHAP önem sıralamasında en belirleyici ilk beş metrik sırasıyla `loc` 0.0531, `iv(g)` 0.0414, `lOBlank` 0.0382, `lOCode` 0.0145 ve `uniq_Opnd` 0.0136 ortalama mutlak katkı değerleriyle öne çıkar.

What-If simülatörü, seçilen modülün en etkili 5 metriğini belirler, her metrik için veri setindeki hatasız modüllerin medyan değerini hedef referans olarak hesaplar ve kullanıcının kaydırıcılarla yaptığı değişiklikleri doğrudan aktif pipeline'ın `predict_proba` metoduna göndererek eski ve yeni risk skorunu karşılaştırır.

#### Python Statik Kod Tarama Algoritması

`src/code_analyzer.py` ve `src/project_scanner.py` modülleri, yüklenen her `.py` dosyasını Radon kütüphanesinin `raw.analyze`, `complexity.cc_visit` ve `metrics.h_visit` fonksiyonlarıyla ayrıştırır. Çıkarılan ham satır sayıları, fonksiyon bazlı döngüsel karmaşıklık toplamları ve Halstead operatör/operand istatistikleri 21 boyutlu NASA PROMISE öznitelik vektörüne eşlenir. ZIP arşivlerinde `__pycache__`, `.venv`, `node_modules` gibi yardımcı klasörler elenir, sözdizimi bozuk dosyalar güvenli biçimde atlanır.

### 4.4 API ve Modül Yapısı

FastAPI uygulamasında yer alan 14 REST endpoint'in görev dağılımı aşağıda verilmiştir:

| HTTP Metodu ve Yol | Görev |
| :--- | :--- |
| `GET /api/health` | Servis sağlık durumunu ve marka bilgisini döndürür. |
| `GET /api/engine` | Aktif motorun kıyaslama tablosunu, hata matrisini, efor eğrisini ve global SHAP özetini verir. |
| `PATCH /api/settings` | Karar eşiğini, QA bütçe yüzdesini veya aktif motor kipini günceller. |
| `GET /api/workspace` | Aktif çalışma alanındaki sıralı modül listesini ve özet istatistikleri döndürür. |
| `DELETE /api/workspace` | Aktif analiz çalışma alanını temizler. |
| `POST /api/analyze/sample-project` | Yerleşik 6 modüllü örnek Python projesini tarayıp puanlar. |
| `POST /api/analyze/sample-csv` | Yerleşik 320 modüllü örnek metrik CSV verisini puanlar. |
| `POST /api/analyze/code` | Yüklenen `.py` dosyalarını veya `.zip` arşivini tarayıp risk tahminlerini üretir. |
| `POST /api/analyze/csv` | Yüklenen metrik CSV dosyasını temizler, şemaya hizalar ve puanlar. |
| `GET /api/workspace/export-csv` | Önceliklendirilmiş modül tablosunu UTF-8 BOM uyumlu CSV akışı olarak indirir. |
| `GET /api/workspace/modules/{row_index}` | Seçilen modülün yerel SHAP katkılarını, kaynak kod detayını ve What-If sınırlarını döndürür. |
| `POST /api/workspace/what-if` | Değiştirilen metrik değerleriyle yeni risk olasılığını ve risk seviyesi farkını hesaplar. |
| `POST /api/studio/inspect-csv` | Stüdyo'ya yüklenen etiketli CSV dosyasının şemasını ve önerilen sütunları inceler. |
| `POST /api/studio/train` | Seçilen şema ve dengesizlik stratejisiyle 3 modeli çapraz doğrulamayla eğitir. |

### 4.5 Önemli Kod Bölümleri

Aşağıda sistemin çekirdek iş mantığını temsil eden üç kritik kod bölümü doğrudan proje kaynak dosyalarından alınmıştır.

Birinci bölüm, `src/modeling.py` içinde veri sızıntısını önlemek üzere `StandardScaler`, `SMOTE` ve sınıflandırıcıyı tek bir `ImbPipeline` altında birleştiren fabrika fonksiyonudur:

```python
def build_training_pipeline(
    model_name: str,
    imbalance_strategy: ImbalanceStrategy,
    pos_weight: float,
    k_neighbors: int = 5,
    random_state: int = 42,
) -> ImbPipeline:
    """Create a leak-free imblearn Pipeline: scaler -> optional SMOTE -> classifier."""
    steps: list[tuple[str, object]] = [("scaler", StandardScaler())]

    if imbalance_strategy == "smote":
        steps.append(
            (
                "smote",
                SMOTE(
                    k_neighbors=max(1, k_neighbors),
                    random_state=random_state,
                ),
            )
        )

    steps.append(
        (
            "classifier",
            _build_estimator(
                model_name=model_name,
                imbalance_strategy=imbalance_strategy,
                pos_weight=pos_weight,
                random_state=random_state,
            ),
        )
    )
    return ImbPipeline(steps=steps)
```

İkinci bölüm, `src/explainability.py` içinde XGBoost 3.x sürümlerinde `shap.TreeExplainer` ile yaşanan `base_score` uyumsuzluğunu aşmak için eklenen yerel TreeSHAP hesaplama mekanizmasıdır:

```python
if isinstance(classifier, XGBClassifier):
    try:
        explainer = shap.TreeExplainer(classifier)
        raw_shap = _normalize_shap_output(explainer.shap_values(X_scaled))
        base_value = _normalize_expected_value(explainer.expected_value)
        return raw_shap, base_value
    except (ValueError, TypeError):
        # Fallback to XGBoost's native exact TreeSHAP engine
        booster = classifier.get_booster()
        contribs = booster.predict(
            xgb.DMatrix(X_scaled, feature_names=feature_names),
            pred_contribs=True,
        )
        raw_shap = np.asarray(contribs[:, :-1], dtype=float)
        base_value = float(np.mean(contribs[:, -1]))
        return raw_shap, base_value
```

Üçüncü bölüm, `src/explainability.py` içindeki etkileşimli What-If simülasyon fonksiyonudur. Kullanıcının arayüzde kaydırdığı metrikler ham modül satırına uygulanır ve aktif pipeline üzerinden yeni olasılık hesaplanır:

```python
def simulate_what_if_risk(
    pipeline: ImbPipeline,
    original_row: pd.Series,
    modified_values: Mapping[str, float],
) -> WhatIfSimulationResult:
    """Recompute defect risk after applying user-defined metric refactoring adjustments."""
    original_df = pd.DataFrame([original_row])
    modified_row = original_row.copy()
    for feature, new_val in modified_values.items():
        if feature in modified_row.index:
            modified_row[feature] = float(new_val)
    modified_df = pd.DataFrame([modified_row])

    orig_prob = float(pipeline.predict_proba(original_df)[0, 1])
    sim_prob = float(pipeline.predict_proba(modified_df)[0, 1])
    abs_delta = sim_prob - orig_prob
    rel_delta_pct = (abs_delta / orig_prob * 100.0) if orig_prob > 1e-9 else 0.0
```

### 4.6 Uygulama Ekran Görüntüleri

Revcode canlı ortamda çalıştırılarak temel kullanıcı ekranları doğrulanmış ve görsel kayıtlar alınmıştır.

Şekil 4, Modüller ekranındaki öncelik sıralı risk listesini, yerel SHAP katkılarını ve `analytics/legacy_report_sync.py` dosyası üzerinde yürütülen canlı What-If simülasyonunu göstermektedir. Modülün başlangıç riski yüzde 58.9 iken temel karmaşıklık ve satır sayısı metrikleri temiz medyan düzeyine çekildiğinde riskin yüzde 37.0 düzeyine gerilediği, yani 21.9 puanlık bir düşüş sağlandığı görülmektedir.

**Şekil 4:** Revcode Modüller Paneli, Yerel SHAP ve Canlı What-If Refactoring Simülasyonu.

Şekil 5, Motor ve Kalibrasyon ekranındaki dört analitik bileşeni bir arada sunmaktadır. Ekran üzerinde hata matrisi, karar eşiğine göre yanlış negatif ve yanlış pozitif değişim eğrisi, efor odaklı kümülatif yakalama eğrisi ve NASA çekirdek modelinin global SHAP etkenleri yer alır.

**Şekil 5:** Revcode Motor ve Kalibrasyon Analitik Görünümü.

Şekil 6, en riskli yüzde 20'lik modül diliminin toplam hataların yüzde 40.5'ini yakaladığını ve rastgele incelemeye kıyasla 2.03x kaldıraç sağladığını gösteren efor odaklı yakalama eğrisini yakından sunmaktadır.

**Şekil 6:** Efor Odaklı Kümülatif Hata Yakalama Eğrisi.

---

## 5. Yazılım Testleri

### 5.1 Test Stratejisi

Revcode için piramit yaklaşımına uygun üç katmanlı bir doğrulama stratejisi uygulanmıştır:

1. **Birim Testleri:** Veri temizleme, kısmi CSV hizalama, ZIP arşiv tarama, SHAP katkı tutarlılığı, What-If risk düşüşü, eşik takası ve Radon statik metrik çıkarımı izole fonksiyonlar halinde `pytest` ile test edilir.
2. **API Entegrasyon Testleri:** FastAPI'nin `TestClient` aracı kullanılarak gerçek HTTP istekleriyle sağlık kontrolü, motor telemetrisi, örnek proje taraması, modül detay sorgusu, What-If simülasyonu, CSV dışa aktarma, Stüdyo özel model eğitimi ve güvenli motor geri dönüşü uçtan uca doğrulanır.
3. **Ön Yüz Derleme ve Canlı Arayüz Doğrulaması:** TypeScript tip denetimi `tsc -b` ve Vite üretim derlemesi `vite build` ile kontrol edilir; ardından canlı sunucu üzerinde tarayıcı denetimi yapılarak arayüz akışları ve görsel bütünlük teyit edilir.

### 5.2 Birim Testleri

`tests/test_pipeline.py` dosyasında tanımlı birim testleri şunlardır:

- `test_pretrained_real_nasa_bundle_loaded`: Disk üzerindeki `models/pretrained_defect_bundle.joblib` dosyasının varlığını, 10.000'den fazla temiz eğitim modülü içerdiğini ve JM1, KC1, PC1, KC2 depolarını kapsadığını doğrular.
- `test_ensure_sample_dataset_and_dirty_csv_cleaning`: Sentetik veri üreticisinin çalıştığını; `?`, `NaN`, `inf`, `-inf` ve hatalı metin değerleri barındıran kirli CSV verisinin eksiksiz temizlendiğini sınar.
- `test_unlabeled_partial_csv_inference_alignment`: Yalnızca 4 metrik sütunu içeren etiketsiz bir CSV dosyasının 21 sütunluk NASA şemasına hizalandığını, `locCodeAndComment` varyasyonunun doğru eşlendiğini ve kalan 17 sütunun medyanlarla doldurulduğunu doğrular.
- `test_multi_file_and_zip_python_scanner`: Yerleşik 6 modüllü proje taramasını, ZIP arşivinde `__pycache__` dizininin dışlanmasını, sözdizimi hatalı dosyanın atlananlar listesine yazılmasını ve bozuk ZIP akışında `ValueError` fırlatılmasını test eder.
- `test_shap_and_what_if_consistency`: `Logistic Regression`, `Random Forest` ve `XGBoost` modellerinin tamamı için parametrik olarak çalışır; global ve yerel SHAP boyutlarını doğrular ve en riskli modül temiz medyan değerlerine çekildiğinde risk olasılığının düştüğünü kanıtlar.
- `test_threshold_effort_and_radon_analyzer`: Düşük karar eşiğinde Recall değerinin yüksek eşiğe göre azalmadığını, efor odaklı eğride ilk yüzde 20 dilimin yüzde 20'den fazla hata yakaladığını, öncelik tablosunun monoton azalan sıralandığını ve Radon'un karmaşık Python örneğinde döngüsel karmaşıklığı 10 ve üzerinde ölçtüğünü doğrular.

### 5.3 Entegrasyon Testleri

`test_fastapi_end_to_end_workflow` testi, tüm API yaşam döngüsünü tek bir ardışık akışta doğrular:

1. `GET /api/health` ve `GET /api/engine` uçlarından marka kimliği ve 11.255 modüllük eğitim bilgisi alınır.
2. `POST /api/analyze/sample-project` ile 6 modüllü örnek Python projesi taranır.
3. En riskli modül için `GET /api/workspace/modules/{row_index}` çağrılır; yerel SHAP listesinin ve Radon kod detayının dolu geldiği kontrol edilir.
4. `POST /api/workspace/what-if` ile temiz medyan yaması gönderilir ve yeni risk yüzdesinin döndüğü doğrulanır.
5. `GET /api/workspace/export-csv` yanıtının `text/csv` içerik tipinde olduğu doğrulanır.
6. `POST /api/studio/inspect-csv` ve `POST /api/studio/train` ile özel sütunlu bir süreç modeli eğitilip aktif edilir.
7. Özel şemalı model aktifken `POST /api/analyze/code` çağrılır; sistemin çökmeden NASA çekirdek motoruna geri döndüğü ve `engine_fallback_notice` alanını doldurduğu doğrulanır.
8. `PATCH /api/settings` ile ayarlar tekrar NASA çekirdek motoruna çekilir.

### 5.4 Fonksiyonel Test Senaryoları

| Senaryo Kodu | Senaryo Adı | Girdi | Beklenen Sonuç | Durum |
| :--- | :--- | :--- | :--- | :--- |
| TC-01 | Örnek Python Projesi Taraması | Yerleşik 6 `.py` dosyası | 6 modül risk sırasına dizilir, en riskli dosya üstte yer alır | Başarılı |
| TC-02 | Bozuk Dosyalı ZIP Yükleme | Geçerli `.py`, `__pycache__` ve sözdizimi hatalı `.py` içeren ZIP | Yalnızca geçerli dosya puanlanır, bozuk dosya atlananlar listesinde görünür | Başarılı |
| TC-03 | Kirli ve Kısmi CSV Puanlama | `?`, `NaN`, `inf` ve 4 PROMISE sütunlu CSV | Hatalı hücreler temizlenir, 17 eksik sütun medyanla doldurulur | Başarılı |
| TC-04 | Canlı What-If Simülasyonu | `legacy_report_sync.py` metriklerinin temiz medyana çekilmesi | Risk olasılığı yüzde 58.9'dan yüzde 37.0'a düşer | Başarılı |
| TC-05 | Karar Eşiği Güncelleme | Eşiğin 0.20 ve 0.80 değerlerine taşınması | Düşük eşikte Recall artar, hata matrisi anlık yenilenir | Başarılı |
| TC-06 | Stüdyo Eğitimi ve Fallback | 3 özel sütunlu CSV eğitimi sonrası `.py` yükleme | Özel model eğitilir, Python taramasında NASA motoruna güvenli geçiş yapılır | Başarılı |

### 5.5 Test Sonuçları

Otomatik test paketi ve derleme kontrollerinin tamamı hatasız tamamlanmıştır:

- **Pytest Sonucu:** `pytest -v tests/test_pipeline.py` komutu çalıştırılmış ve parametrik testlerle birlikte toplam **9 testin 9'u da PASSED** sonucunu vermiştir.
- **Ön Yüz Derleme Sonucu:** `npm run build` komutuyla yürütülen TypeScript tip denetimi ve Vite üretim paketlemesi sıfır hata ile tamamlanmıştır.
- **Canlı Tarayıcı Denetimi:** `http://localhost:8000` adresinde çalışan uygulama üzerinde tüm ana sekmeler, grafikler, What-If simülasyonu ve CSV dışa aktarma akışları görsel olarak doğrulanmıştır.

### 5.6 Tespit Edilen ve Giderilen Hatalar

Geliştirme ve test sürecinde beş somut teknik hata tespit edilmiş ve kalıcı biçimde çözülmüştür:

1. **XGBoost 3.0.5 ile SHAP 0.47.2 `base_score` Uyumsuzluğu:** XGBoost 3.x sürümlerinde model JSON çıktısındaki `base_score` değeri köşeli parantezli metin biçiminde döndüğü için `shap.TreeExplainer` nesnesi `ValueError` hatası vermiştir. Çözüm olarak `src/explainability.py` içine XGBoost'un yerleşik `pred_contribs=True` tam TreeSHAP motoruna otomatik geçiş yapan güvenli bir yedek yol eklenmiştir.
2. **OpenML NASA Veri Seti Kolon Adı Farklılığı:** OpenML üzerindeki JM1, KC1 ve PC1 veri setlerinde 16. sütun `locCodeAndComment` biçiminde yazılırken standart PROMISE şeması `lOCodeAndComment` adını kullanır; ayrıca PC1 büyük harfli Halstead sütunları, KC2 ise hedef olarak `problems` adını kullanır. Bu uyumsuzluk `src/data_loader.py` içindeki `PROMISE_COLUMN_ALIASES` sözlüğü ve eğitim betiğindeki normalizasyon haritasıyla giderilmiştir.
3. **JM1 Veri Setindeki Mükerrer Satır Kaynaklı Veri Sızıntısı:** Ham derlemdeki 14.625 satır incelendiğinde çok sayıda birebir aynı özellik vektörüne sahip modül tespit edilmiştir. Çapraz doğrulama öncesinde 21 öznitelik üzerinde tekilleştirme uygulanarak 11.255 benzersiz modül bırakılmış ve aşırı iyimser doğrulama skorları engellenmiştir.
4. **Pandas Tip Dönüşümü `FutureWarning` Uyarısı:** Eksik belirteçlerin `.replace()` ile dönüştürülmesi Pandas 2.x sürümlerinde gelecek sürüm uyarısı üretmiştir. Kod `.where()` tabanlı açık maskeleme mantığına geçirilerek uyarı tamamen ortadan kaldırılmıştır.
5. **Özel Şemalı Modelde Python Tarama Çökmesi:** Kullanıcı Stüdyo ekranında PROMISE dışı sütunlarla özel bir model eğittiğinde, Python kodu taraması 21 PROMISE metriği ürettiği için özellik uyuşmazlığı oluşma riski belirlenmiştir. `api/main.py` içinde şema uyumluluğu denetimi eklenmiş, uyumsuzluk halinde taramanın otomatik olarak NASA çekirdek motoruyla yürütülüp kullanıcıya bildirilmesi sağlanmıştır.

---

## 6. Sonuç ve Değerlendirme

### 6.1 Gerçekleştirilen Gereksinimler

Proje kapsamında belirlenen tüm zorunlu ve önerilen gereksinimler eksiksiz biçimde hayata geçirilmiştir. Revcode, kullanıcıyı ham veri hazırlama ve eğitim adımlarına zorlamadan, gerçek NASA PROMISE projeleriyle önceden eğitilmiş bir çekirdek motorla anında çalışır. Hem Python kaynak kodlarını hem de metrik CSV dosyalarını işleyebilir, her modülün risk skorunu SHAP değerleriyle açıklayabilir, What-If simülatörüyle yeniden düzenleme etkisini canlı hesaplayabilir ve Stüdyo sekmesiyle kuruma özel modellerin eğitilmesine izin verir. Tüm iş mantığı 9 otomatik test ve canlı arayüz kontrolleriyle doğrulanmıştır.

### 6.2 Proje Kapsamında Karşılaşılan Sorunlar

Geliştirme sürecinde üç temel mühendislik zorluğuyla karşılaşılmıştır. İlk zorluk, akademik NASA veri setlerinin C ve C++ projelerinden derlenmiş olması nedeniyle Python kaynak kodlarıyla doğrudan eşleştirilmesi aşamasında ortaya çıkmıştır. İkinci zorluk, yazılım hata veri setlerindeki belirgin sınıf dengesizliği nedeniyle yalnızca doğruluk oranına bakan modellerin hatalı modülleri gözden kaçırma eğilimi göstermesidir. Üçüncü zorluk ise Python 3.13 ortamında güncel `xgboost`, `shap` ve `pandas` sürümleri arasındaki arayüz farklılıklarının kararlı biçimde uyumlu hale getirilmesidir.

### 6.3 Kullanılan Çözüm Yaklaşımları

C/C++ veri setleri ile Python analizinin köprülenmesi için dil bağımsız statik yazılım metrikleri esas alınmıştır. McCabe döngüsel karmaşıklığı ve Halstead operatör/operand ölçümleri tüm yapısal programlama dillerinde ortak anlam taşıdığı için Radon AST çıktıları 21 boyutlu NASA vektörüne eşlenmiştir. Sınıf dengesizliği problemi, her çapraz doğrulama katının yalnızca eğitim bölümünde çalışan SMOTE pipeline mimarisi ve PR-AUC odaklı şampiyon seçimiyle yönetilmiştir. Kütüphane sürüm farkları ise açık yedek hesaplama yolları ve kapsamlı `pytest` regresyon testleriyle kontrol altına alınmıştır.

### 6.4 Projenin Sınırlılıkları

Revcode'un dürüst biçimde dikkate alınması gereken dört temel sınırlılığı vardır:

1. **Alan Kayması:** Çekirdek model C ve C++ tabanlı NASA havacılık yazılımları üzerinde eğitilmiştir. Python gibi dinamik ve daha kısa sözdizimine sahip bir dilde satır sayısı ve operatör dağılımları farklılık gösterebilir; bu nedenle Python taramalarında üretilen skorlar mutlak hata olasılığından ziyade göreceli risk sıralaması olarak yorumlanmalıdır.
2. **Süreç Metriklerinin Eksikliği:** Mevcut model yalnızca anlık statik kod metriklerini kullanır. Bir dosyanın Git geçmişinde kaç kez değiştiği, kaç farklı geliştirici tarafından düzenlendiği veya son sürümde ne kadar kod sirkülasyonu yaşadığı gibi süreç metrikleri henüz modele dahil değildir.
3. **Oturum Belleğine Bağımlı Durum:** Çalışma alanı ve Stüdyo'da eğitilen özel modeller sunucu belleğinde tutulur. Sunucu yeniden başlatıldığında oturum verileri sıfırlanır; yalnızca ön eğitimli NASA paketi diskten geri yüklenir.
4. **Tek Dil Desteği:** Doğrudan kaynak kod taraması şu an yalnızca Python dosyaları için çalışır. Diğer dillerdeki projeler harici metrik çıkarıcılarla oluşturulan CSV dosyaları üzerinden analiz edilebilir.

### 6.5 Gelecekte Yapılabilecek İyileştirmeler

Revcode'un bir sonraki geliştirme fazlarında şu iyileştirmeler planlanabilir:

- **Git Süreç Metriklerinin Eklenmesi:** Commit sıklığı, kod sirkülasyonu ve geliştirici sayısı gibi değişiklik geçmişi metriklerinin statik metriklerle birleştirilmesi tahmin başarımını anlamlı ölçüde yükseltecektir.
- **Python Odaklı Etiketli Veri Setleriyle İnce Ayar:** Açık kaynaklı Python depolarından toplanan gerçek hata kayıtlarıyla çekirdek modelin yeniden eğitilmesi alan kaymasını azaltacaktır.
- **Çoklu Dil AST Desteği:** Tree-sitter tabanlı genel bir ayrıştırıcı eklenerek Java, TypeScript, C ve C++ dosyalarının doğrudan taranması sağlanabilir.
- **CI/CD ve Kalıcı Veritabanı Entegrasyonu:** GitHub Actions veya GitLab CI içine eklenecek bir komut satırı istemcisiyle her kod birleştirme isteğinde otomatik risk raporu üretilebilir; analiz geçmişi PostgreSQL üzerinde zaman serisi olarak saklanabilir.

---

## 7. Kaynakça

### Akademik Yayınlar

1. Breiman, L. (2001). Random Forests. *Machine Learning*, 45(1), 5-32. DOI: https://doi.org/10.1023/A:1010933404324
2. Chawla, N. V., Bowyer, K. W., Hall, L. O., & Kegelmeyer, W. P. (2002). SMOTE: Synthetic Minority Over-sampling Technique. *Journal of Artificial Intelligence Research*, 16, 321-357. DOI: https://doi.org/10.1613/jair.953
3. Chen, T., & Guestrin, C. (2016). XGBoost: A Scalable Tree Boosting System. *Proceedings of the 22nd ACM SIGKDD International Conference on Knowledge Discovery and Data Mining*, 785-794. DOI: https://doi.org/10.1145/2939672.2939785
4. Halstead, M. H. (1977). *Elements of Software Science*. New York: Elsevier North-Holland. ISBN: 978-0444002051
5. Lundberg, S. M., & Lee, S.-I. (2017). A Unified Approach to Interpreting Model Predictions. *Advances in Neural Information Processing Systems 30*, 4766-4777.
6. McCabe, T. J. (1976). A Complexity Measure. *IEEE Transactions on Software Engineering*, SE-2(4), 308-320. DOI: https://doi.org/10.1109/TSE.1976.233837
7. Menzies, T., Greenwald, J., & Frank, A. (2007). Data Mining Static Code Attributes to Learn Defect Predictors. *IEEE Transactions on Software Engineering*, 33(1), 2-13. DOI: https://doi.org/10.1109/TSE.2007.256941
8. Shepperd, M., Song, Q., Sun, Z., & Mair, C. (2013). Data Quality: Some Comments on the NASA Software Defect Datasets. *IEEE Transactions on Software Engineering*, 39(9), 1208-1215. DOI: https://doi.org/10.1109/TSE.2013.11

### Veri Setleri ve Teknik Dokümantasyonlar

9. OpenML NASA PROMISE Yazılım Hata Veri Setleri: JM1 (ID 1053), KC2 (ID 1063), KC1 (ID 1067), PC1 (ID 1068). https://www.openml.org/
10. FastAPI Resmi Dokümantasyonu. https://fastapi.tiangolo.com/
11. scikit-learn Resmi Dokümantasyonu. https://scikit-learn.org/stable/
12. imbalanced-learn Resmi Dokümantasyonu. https://imbalanced-learn.org/stable/
13. SHAP Kütüphanesi Resmi Dokümantasyonu. https://shap.readthedocs.io/
14. Radon Python Kod Metrikleri Dokümantasyonu. https://radon.readthedocs.io/
15. React Resmi Dokümantasyonu. https://react.dev/
