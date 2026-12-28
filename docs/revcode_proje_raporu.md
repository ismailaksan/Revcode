# Revcode: Yazılım Hata Tahmin ve Kod Risk Analitiği Sistemi

**Yazılım Mühendisliği Proje Dokümanı**

**Proje Adı:** Revcode
**Sürüm:** 2.1
**Hazırlanma Tarihi:** Aralık 2026
**Çalışma Alanı:** Çok Dilli Yazılım Analitiği, Git Süreç Füzyonu ve Makine Öğrenmesi Destekli Kalite Güvencesi

---

## 1. Proje Tanıtımı

### 1.1 Projenin Adı

Bu proje kapsamında geliştirilen yazılımın adı **Revcode** olarak belirlenmiştir. Revcode, çok dilli kaynak kod dosyalarından çıkarılan statik yazılım metrikleri ile Git versiyon kontrol geçmişindeki değişim dinamiklerini birleştirerek yazılım modüllerinin hata riskini tahmin eden, tahmin gerekçelerini açıklayan ve kalite güvence kaynaklarının önceliklendirilmesini sağlayan web tabanlı bir yazılım analitiği platformudur.

### 1.2 Problem Tanımı

Yazılım projeleri büyüdükçe ve aynı kod tabanı içinde birden fazla programlama dili bir arada kullanıldıkça her modülü aynı derinlikte incelemek pratikte mümkün olmaz. Sınırlı sürüm takvimi içinde tüm dosyalara eşit test süresi ayırmak, yüksek risk taşıyan karmaşık veya sürekli elden geçen modüllerin gözden kaçmasına yol açar. Üretim ortamına sızan bir hatanın düzeltme maliyeti, kod inceleme aşamasında yakalanan bir hataya kıyasla çok daha yüksektir.

Geleneksel statik analiz araçları sözdizimi ihlallerini ve sabit eşik değerlerini kontrol eder. Örneğin döngüsel karmaşıklığı 10 değerini aşan fonksiyonları uyarı listesine ekler. Ancak tek bir metriğe dayanan katı kurallar iki önemli noktada yetersiz kalır. Birincisi, satır sayısı, kontrol akışı dallanması ve operatör çeşitliliği arasındaki doğrusal olmayan etkileşimleri yakalayamaz. İkincisi, C++ ve Java gibi yapısal şablon satırları fazla olan dilleri Python veya TypeScript gibi yoğun dillerle aynı satır eşiğine tabi tutarak uzun dilleri haksız yere cezalandırır.

Literatürdeki makine öğrenmesi tabanlı hata tahmin çalışmaları bu sorunu çözmeyi hedefler, fakat akademik çözümlerin büyük bölümü yalnızca tek dilli çevrimdışı deney betiklerinden ibarettir. Son kullanıcının çok dilli kaynak kodunu, Git deposunu veya metrik tablosunu yükleyip doğrudan risk tahmini alabileceği, diller arası yoğunluk farkını dengeleyebileceği, tahminin hangi metriklerden kaynaklandığını görebileceği ve yeniden düzenleme senaryolarını önceden sınayabileceği bütünleşik araçlar oldukça sınırlıdır.

### 1.3 Projenin Amacı

Revcode, yazılım geliştirme ve kalite güvence ekiplerinin kod inceleme ile test eforunu veriye dayalı biçimde yönlendirmesini amaçlar. Sistem beş temel hedef üzerine kurulmuştur:

1. **Hazır tahmin motoruyla anlık kullanım:** Kullanıcıyı önce eğitim verisi bulma ve model eğitme yükünden kurtararak, gerçek NASA PROMISE projeleri üzerinde önceden eğitilmiş bir çekirdek modelle doğrudan risk tahmini sunmak.
2. **Çok dilli kaynak kod, Git deposu ve CSV esnekliği:** Python, C, C++, Java, TypeScript, JavaScript, Go, C#, Rust, Kotlin, PHP ve Ruby olmak üzere 12 programlama dilindeki kaynak dosyalarını, ZIP arşivlerini, GitHub veya yerel Git depolarını ve mevcut CSV metrik tablolarını doğrudan analiz etmek.
3. **Diller arası adil normalizasyon ve Git süreç füzyonu:** Farklı dillerin sözdizimsel uzunluk farklarını literatür tabanlı yoğunluk katsayılarıyla dengelemek ve `git log` üzerinden çıkarılan commit, yazar sayısı ve kod sirkülasyonu metriklerini statik ML riskiyle birleştirmek.
4. **Efor odaklı karar desteği ve açıklanabilirlik:** Modülleri risk olasılığına göre sıralamak, aktif karar eşiğini aşan dosyaları Eşik Üstü etiketiyle ayırıp CSV olarak dışa aktarmak ve her tahminin ardındaki etkenleri SHAP katkılarıyla şeffaf biçimde göstermek.
5. **Etkileşimli yeniden düzenleme simülasyonu:** Geliştiricinin bir modüldeki karmaşıklık veya boyut metriklerini azaltması durumunda hata riskinin ne ölçüde düşeceğini gerçek zamanlı What-If simülatörüyle hesaplamak.

### 1.4 Hedef Kullanıcılar

Revcode üç temel kullanıcı profilinin iş akışlarına göre tasarlanmıştır:

- **Yazılım Geliştiriciler:** Kod birleştirme isteği öncesinde kendi yazdıkları çok dilli modülleri veya yerel Git depolarını tarayarak hem yapısal olarak karmaşık hem de sık değişen Hotspot dosyaları görür ve yeniden düzenleme önceliklerini belirler.
- **Kalite Güvence ve Test Mühendisleri:** Sürüm öncesi kısıtlı test zamanını en riskli modüllere odaklamak için öncelik sıralı listeyi inceler, karar eşiğini ekibin yanlış negatif toleransına göre ayarlar ve yalnızca Eşik Üstü modülleri veya tüm listeyi CSV olarak dışa aktarır.
- **Teknik Liderler ve ML Destekli Kalite Yöneticileri:** Modelin çapraz doğrulama başarımını, dil bazlı risk dağılımını, efor odaklı yakalama eğrisini ve global risk etkenlerini izler; ihtiyaç halinde kurumun kendi geçmiş hata kayıtlarıyla Stüdyo sekmesinden özel bir tahmin motoru eğitir.

### 1.5 Projenin Kapsamı

Proje uçtan uca çalışan tam yığın bir web uygulaması olarak geliştirilmiştir. Arka uçta FastAPI tabanlı REST API ve makine öğrenmesi çekirdeği, ön yüzde ise React ile TypeScript tabanlı tek sayfa uygulaması yer alır.

Sistem kapsamında yer alan temel bileşenler şunlardır:

- NASA PROMISE derlemindeki JM1, KC1, PC1 ve KC2 veri setlerinin OpenML üzerinden indirilip tekilleştirilmesiyle eğitilmiş ön eğitimli tahmin paketi.
- Python dosyaları için Radon AST, diğer 11 programlama dili için Lizard ve Pygments sözcük çözümleyicisini kullanarak 21 NASA PROMISE metriğini ve fonksiyon bazlı karmaşıklık tablosunu çıkaran çok dilli tarayıcı modülü.
- Capers Jones ve Rosetta Code literatürüne dayanan yumuşatılmış dil yoğunluk katsayılarıyla diller arası boyut ve hacim yanlılığını gideren kalibrasyon katmanı.
- Uzak HTTPS Git depolarını sığ geçmişle klonlayan veya yerel Git klasörlerindeki `git log --numstat` kayıtlarını okuyarak commit sıklığı, geliştirici çeşitliliği, kod sirkülasyonu ve Hotspot riskini hesaplayan Git süreç analizörü.
- Eksik değerleri, sonsuz değerleri ve kolon adı farklılıklarını otomatik temizleyen CSV yükleme ve hizalama katmanı.
- Logistic Regression, Random Forest ve XGBoost algoritmalarını 5 katlı StratifiedKFold ve SMOTE dengesizlik giderme hattıyla kıyaslayan modelleme çekirdeği.
- Global ve yerel SHAP açıklamalarıyla birlikte çalışan etkileşimli What-If risk simülatörü.
- Karar eşiği kaydırıcısı, Eşik Üstü filtreleme, çift modlu QA CSV dışa aktarma, hata matrisi ve efor odaklı kümülatif yakalama eğrisi.
- Kullanıcının kendi etiketli CSV verisiyle özel şemalı model eğitebildiği Revcode Stüdyo modülü.

Kullanıcı kimlik doğrulaması, kalıcı ilişkisel veritabanı üzerinde sürüm geçmişi saklama ve GitHub Pull Request olaylarına otomatik yorum yazan webhook botu mevcut sürüm kapsamının dışında bırakılmış olup gelecek geliştirme planında ele alınmıştır.

---

## 2. Gereksinim Analizi

### 2.1 Fonksiyonel Gereksinimler

Sistemin yerine getirmesi gereken işlevsel gereksinimler aşağıda kimlik numaralarıyla listelenmiştir:

| Kod | Kategori | Gereksinim Tanımı |
| :--- | :--- | :--- |
| FR-01 | Çok Dilli Kod Analizi | Sistem; Python, C, C++, Java, TypeScript, JavaScript, Go, C#, Rust, Kotlin, PHP ve Ruby uzantılı kaynak dosyaları ile `.zip` arşivlerini kabul etmeli ve 21 statik kod metriğini otomatik çıkarmalıdır. |
| FR-02 | Metrik CSV Analizi | Sistem, NASA PROMISE şemasıyla uyumlu veya kısmi metrik sütunları içeren CSV dosyalarını yüklemeli, kolon adı varyasyonlarını eşlemeli ve eksik isteğe bağlı sütunları eğitim medyanlarıyla doldurmalıdır. |
| FR-03 | Veri Temizleme | Sistem, CSV dosyalarındaki `?`, `NaN`, boş metin ve sonsuz değerleri otomatik tespit edip temizlemeli, sayısal tip dönüşümünü hatasız tamamlamalıdır. |
| FR-04 | Ön Eğitimli Tahmin | Sistem, açılışta önceden eğitilmiş NASA PROMISE çekirdek modelini belleğe yüklemeli ve kullanıcıdan eğitim beklemeden anında modül risk puanlaması yapmalıdır. |
| FR-05 | Çok Dilli Hızlı Demo | Sistem, harici dosya gerektirmeden 8 modüllü ve 5 dilli Git geçmişli örnek projeyi, 6 modüllü Python projesini ve 60 modüllü örnek metrik CSV verisini tek tıkla analiz edebilmelidir. |
| FR-06 | Modül Risk Paneli | Sistem, analiz edilen tüm modülleri risk olasılığına göre büyükten küçüğe sıralamalı; Yüksek, Orta ve Düşük risk seviyelerinin yanı sıra aktif eşiğe göre Eşik Üstü veya Temiz etiketlerini, dil filtrelerini ve Hotspot filtresini sunmalıdır. |
| FR-07 | Çift Modlu CSV İndirme | Sistem, hem tüm sıralanmış modül listesini hem de yalnızca aktif karar eşiğinin üzerinde kalan Eşik Üstü modülleri ayrı butonlarla UTF-8 BOM uyumlu CSV dosyası olarak indirebilmelidir. |
| FR-08 | Açıklanabilirlik | Sistem, aktif model için global özellik önem sıralamasını ve kullanıcının seçtiği herhangi bir modül için yerel SHAP katkı değerlerini hesaplayıp görselleştirmelidir. |
| FR-09 | What-If Simülasyonu | Sistem, seçilen modülün en etkili 5 metriğini etkileşimli kaydırıcılarla değiştirerek yeni birleşik hata olasılığını ve risk düşüş farkını anlık hesaplamalıdır. |
| FR-10 | Eşik ve Efor Analizi | Sistem, 0.05 ile 0.95 aralığında karar eşiği ayarına izin vermeli; hata matrisini, yanlış negatif ve yanlış pozitif sayılarını ve en riskli yüzde 10, 20, 30 dilimlerinin hata yakalama oranlarını güncellemelidir. |
| FR-11 | Stüdyo Özel Eğitimi | Sistem, etiketli bir CSV dosyasından hedef ve özellik sütunlarının seçilmesine, SMOTE veya sınıf ağırlığı stratejisinin belirlenmesine ve 3 model ailesinin çapraz doğrulamayla eğitilip aktif motor olarak atanmasına olanak tanımalıdır. |
| FR-12 | Güvenli Motor Geri Dönüşü | Özel şemalı bir model aktifken kaynak kod tarandığında sistem şema uyumsuzluğunu algılamalı, otomatik olarak NASA çekirdek motoruna geri dönmeli ve kullanıcıyı bilgilendirmelidir. |
| FR-13 | Dil Yoğunluk Normalizasyonu | Sistem, karma dilli projelerde sözdizimsel şablon farkını dengelemek için boyut ve Halstead hacim metriklerini dil katsayısına göre kalibre edebilmeli ve bu ayarın arayüzden canlı açılıp kapatılmasına izin vermelidir. |
| FR-14 | Git Süreç ve Hotspot Analizi | Sistem, uzak HTTPS Git adreslerinden, yerel Git klasörlerinden veya `.git` dizini barındıran ZIP arşivlerinden commit, yazar, kod sirkülasyonu ve tazelik metriklerini çıkarıp statik ML skoruyla birleştirmelidir. |

### 2.2 Fonksiyonel Olmayan Gereksinimler

Sistemin kalite, güvenlik, başarım ve bakım niteliklerini belirleyen fonksiyonel olmayan gereksinimler şunlardır:

| Kod | Nitelik | Gereksinim Tanımı |
| :--- | :--- | :--- |
| NFR-01 | Başarım | Ön eğitimli çekirdek paketi 6.06 MB boyutunda kalmalı, sunucu başlangıcında belleğe alınmalı ve çok dilli örnek proje taraması ile tekil What-If istekleri 1 saniyenin altında yanıt vermelidir. |
| NFR-02 | Veri Sızıntısı Önleme | Tüm model eğitimlerinde ölçeklendirme ve SMOTE örnek üretimi yalnızca `imblearn.pipeline.Pipeline` içinde ve her çapraz doğrulama katının eğitim bölümü üzerinde çalışmalıdır. |
| NFR-03 | Arşiv ve Git Güvenliği | ZIP tarayıcı en fazla 250 kaynak dosya ve 15 MB kaynak boyutu sınırı uygulamalı; Git komutları kabuk yorumlayıcısı olmadan argüman listesiyle ve zaman aşımı sınırıyla salt okunur çalıştırılmalıdır. |
| NFR-04 | Kullanılabilirlik | Arayüz tamamen Türkçe olmalı, beyaz ve sade bir renk paleti üzerinde yüksek kontrastlı okunabilir tipografi ve kademeli gezinme sunmalıdır. |
| NFR-05 | Modülerlik | Çok dilli statik analizör, Git süreç analizörü, ML çekirdeği, HTTP API katmanı ve React arayüzü birbirinden ayrılmış modüller halinde geliştirilmeli; API istekleri Pydantic şemalarıyla doğrulanmalıdır. |
| NFR-06 | Hata Dayanıklılığı | Sözdizimi bozuk kaynak dosyaları veya Git geçmişi bulunmayan klasörler taramayı durdurmamalı; bozuk dosyalar atlananlar listesine eklenmeli, Git verisi yoksa saf statik ML puanlamasına devam edilmelidir. |
| NFR-07 | Taşınabilirlik | Uygulama Python 3.10 ve üzeri ortamlarda, Node.js ile derlenen statik ön yüz dosyaları tek bir Uvicorn sunucusu üzerinden sunulacak biçimde çalışabilmelidir. |

### 2.3 Kullanıcı Hikâyeleri

Aşağıdaki dört kullanıcı hikâyesi, Revcode içinde doğrudan uygulanan ve otomatik testlerle doğrulanan gerçek iş akışlarına dayanmaktadır.

**US-01: Çok Dilli Proje ve Git Deposu Risk Taraması**
Bir yazılım geliştirici olarak, Python, C++, TypeScript, Java ve Go dosyalarından oluşan kod arşivimi veya doğrudan Git depo adresimi sisteme vermek ve dil normalizasyonunu aktif etmek istiyorum; böylece farklı dillerdeki modüllerin şablon uzunluğuna göre değil, gerçek yapısal karmaşıklık ve Git değişim yoğunluğuna göre adil biçimde sıralandığını görebilirim.

**US-02: Modül Bazlı SHAP, Git Hotspot ve What-If Simülasyonu**
Bir yazılım geliştirici olarak, yüksek riskli çıkan bir modülün statik ML skorunu, Git süreç geçmişini ve yerel SHAP kök nedenlerini bir arada görmek ve karmaşıklığı düşürdüğümde riskin ne kadar azalacağını önceden denemek istiyorum; böylece yeniden düzenleme eforumu en yüksek etkiyi yaratacak dosyalara yönlendirebilirim.

**US-03: Karar Eşiği Kalibrasyonu ve Eşik Üstü QA Listesi İndirme**
Bir kalite güvence mühendisi olarak, karar eşiğini ekibimizin yanlış negatif toleransına göre ayarlamak, Modüller ekranında hangi dosyaların Eşik Üstü olarak işaretlendiğini anında görmek ve yalnızca Eşik Üstü modülleri ayrı bir CSV dosyası olarak indirmek istiyorum; böylece test planını doğrudan incelemeye girecek dosyalar üzerine kurabilirim.

**US-04: Kuruma Özel Veri Setiyle Model Eğitimi**
Bir teknik lider olarak, kendi projemize ait geçmiş metrik ve hata kayıtlarını Stüdyo ekranından yükleyip hedef sütunu seçerek yeni bir tahmin motoru eğitmek istiyorum; böylece genel NASA modeline ek olarak kendi kod tabanımıza özel bir modelle analiz yapabilirim.

### 2.4 Kullanıcı Hikâyelerine Ait Kabul Kriterleri

Her kullanıcı hikâyesi için doğrulanabilir kabul kriterleri aşağıda tanımlanmıştır:

**US-01 Kabul Kriterleri:**
- Kullanıcı desteklenen 12 dilden kaynak dosyaları, `.zip` arşivi veya geçerli bir Git depo yolu gönderdiğinde sistem her dosya için 21 PROMISE metriğini, dil etiketini ve varsa `git log` süreç metriklerini çıkarır.
- Kullanıcı Dil Normalizasyonu düğmesini açıp kapattığında `PATCH /api/settings` üzerinden C++ ve Java gibi uzun dillerin kalibre edilmiş statik risk skorları yeniden hesaplanarak liste anında güncellenir.
- Arşiv içinde `__pycache__`, `node_modules` veya sözdizimi hatalı dosya varsa bunlar taramayı çökertmeden atlanır.

**US-02 Kabul Kriterleri:**
- Modül listesinden bir kayıt seçildiğinde sistem yerel SHAP katkılarını, dil içi yüzdelik dilimini ve Git geçmişi varsa Statik ML ile Git Süreç risk ayrıştırmasını gösterir.
- What-If paneli, seçilen modül için en etkili 5 değiştirilebilir metrik kaydırıcısı ve temiz modül medyan hedefini sunar.
- Kullanıcı kaydırıcı değerlerini düşürdüğünde API `POST /api/workspace/what-if` üzerinden yeni birleşik risk yüzdesini ve mutlak puan değişimini anında döndürür.

**US-03 Kabul Kriterleri:**
- Kullanıcı karar eşiğini değiştirdiğinde hem Model ve Kalibrasyon ekranındaki hata matrisi hem de Modüller listesindeki Eşik Üstü sayacı ve kart etiketleri anında güncellenir.
- Kullanıcı Eşik Üstü CSV butonuna tıkladığında `GET /api/workspace/export-csv?only_above_threshold=true` çağrılır ve indirilen dosyada yalnızca `Tahmin (Eşik)` değeri `Eşik Üstü` olan satırlar yer alır.
- Efor odaklı analiz grafiği, en riskli yüzde 10, yüzde 20 ve yüzde 30 dilimlerindeki kümülatif hata yakalama yüzdelerini ve kaldıraç katsayısını gösterir.

**US-04 Kabul Kriterleri:**
- Stüdyo ekranına etiketli CSV yüklendiğinde sistem hedef sütunu ve sayısal özellik sütunlarını otomatik önerir ve kullanıcının seçimi değiştirmesine izin verir.
- Eğitim başlatıldığında Logistic Regression, Random Forest ve XGBoost modelleri StratifiedKFold üzerinden eğitilir ve en yüksek PR-AUC değerine sahip model şampiyon seçilir.
- Özel şemalı model aktifken kaynak kod tarandığında sistem NASA çekirdek motoruna güvenli geri dönüş yapar ve arayüzde bilgilendirme mesajı gösterir.

### 2.5 Gereksinim Önceliklendirmesi

Gereksinimler MoSCoW yöntemiyle önceliklendirilmiştir:

| Öncelik | Kapsam | İlgili Gereksinimler |
| :--- | :--- | :--- |
| Must Have | Sistemin temel değerini oluşturan ve olmadan ürünün çalışmayacağı zorunlu işlevler | FR-01, FR-02, FR-03, FR-04, FR-06, FR-08, FR-10, NFR-02, NFR-05 |
| Should Have | Çok dilli adil karşılaştırma, Git süreç zekâsı ve QA eylem akışını güçlendiren özellikler | FR-05, FR-07, FR-09, FR-12, FR-13, FR-14, NFR-01, NFR-03, NFR-04, NFR-06 |
| Could Have | İleri düzey kullanıcılar için esneklik katan ikincil yetenekler | FR-11, NFR-07 |
| Won't Have | Mevcut sürümde bilinçli olarak dışarıda bırakılan ve sonraki fazlara aktarılan özellikler | Kullanıcı oturumu yönetimi, PostgreSQL zaman serisi geçmişi, otomatik GitHub Pull Request yorum botu |

---

## 3. Yazılım Tasarımı

### 3.1 Yazılım Mimarisi

Revcode, sorumlulukların net biçimde ayrıldığı dört katmanlı bir mimari izler. Sunum katmanı, HTTP API katmanı, makine öğrenmesi ve kod analizi iş mantığı katmanı ile kalıcılık katmanı birbirine gevşek bağlıdır. Bu yapı sayesinde çok dilli metrik çıkarıcı, Git süreç analizörü ve makine öğrenmesi çekirdeği doğrudan Python birim testleriyle sınanabilir; ön yüz ise yalnızca JSON sözleşmesine bağımlı kalarak bağımsız geliştirilebilir.

İstemci tarafında React 19 ile oluşturulan tek sayfa uygulaması yer alır. Kullanıcı etkileşimleri REST API çağrılarına dönüştürülerek FastAPI sunucusuna iletilir. Yerel ve üretim çalışma kipinde FastAPI, `frontend/dist` altında derlenen statik React dosyalarını da doğrudan sunar; böylece uygulama tek bir port üzerinden erişilebilir hale gelir.

### 3.2 Kullanılan Teknolojiler

Projede kullanılan temel teknolojiler ve doğrulanmış sürümleri aşağıdaki tabloda özetlenmiştir:

| Katman | Teknoloji | Sürüm | Kullanım Amacı |
| :--- | :--- | :--- | :--- |
| Programlama Dili | Python | 3.13.11 | Arka uç API, çok dilli analiz ve makine öğrenmesi çekirdeği |
| Web API Çatısı | FastAPI ve Uvicorn | 0.168.5 / 0.56.0 | 16 REST endpoint katmanı ve ASGI sunucusu |
| Veri İşleme | pandas ve NumPy | 2.x | Tablo manipülasyonu, temizleme ve vektörel hesaplama |
| Makine Öğrenmesi | scikit-learn | 1.6.1 | Ön işleme, StratifiedKFold, Random Forest, Logistic Regression |
| Dengesizlik Yönetimi | imbalanced-learn | 0.13.0 | Veri sızıntısız SMOTE pipeline yapısı |
| Gradyan Artırma | XGBoost | 3.0.5 | Gradyan artırılmış karar ağaçları sınıflandırıcısı |
| Açıklanabilirlik | SHAP | 0.47.2 | Global ve yerel TreeSHAP ile LinearExplainer hesaplamaları |
| Python AST Analizi | Radon | 6.0.1 | Python dosyaları için McCabe, Halstead ve Bakım İndeksi çıkarımı |
| Çok Dilli Kod Analizi | Lizard ve Pygments | 1.26.2 / 2.19.2 | 12 dilde fonksiyon bazlı döngüsel karmaşıklık ve Halstead sözcük analizi |
| Versiyon Kontrol Analizi | Git CLI | 2.49.0 | Sığ depo klonlama ve `git log --numstat` süreç metrik çıkarımı |
| Ön Yüz Çatısı | React ve TypeScript | 19 / 5.7 | Tip güvenli tek sayfa kullanıcı arayüzü |
| Derleme ve Stil | Vite ve Tailwind CSS | 6 / 4 | Hızlı ön yüz derleme ve sade tasarım sistemi |
| Görselleştirme | Recharts ve Framer Motion | 2 / 12 | Etkileşimli analitik grafikler ve sayfa geçiş animasyonları |
| Test Çatısı | pytest | 8.4.2 | 12 kapsamlı birim ve FastAPI entegrasyon testi |

### 3.3 Teknoloji Seçimlerinin Gerekçeleri

Projenin ilk prototip aşamasında hızlı deneme amacıyla Streamlit değerlendirilmiş, ancak portföy düzeyinde ürün deneyimi, esnek düzen kontrolü ve temiz REST API ayrımı sağlamak için FastAPI ile React mimarisine geçilmiştir. FastAPI, Pydantic şemalarıyla gelen istekleri otomatik doğruladığı ve açık API sözleşmesi ürettiği için tercih edilmiştir.

Çok dilli kaynak kod analizi için hibrit bir ayrıştırıcı mimarisi kurulmuştur. Python dosyalarında `Radon` kütüphanesi yerleşik `ast` ağacıyla tam uyumlu metrikler üretir. C, C++, Java, TypeScript, JavaScript, Go, C#, Rust, Kotlin, PHP ve Ruby dillerinde ise derleyici bağımlılığı gerektirmeyen `Lizard` fonksiyon bazlı McCabe karmaşıklığını çıkarırken, `Pygments` sözcük çözümleyicisi yorum satırlarını ayıklayıp operatör ve operand sayımlarından Halstead metriklerini hesaplar.

Makine öğrenmesi tarafında `imbalanced-learn` kütüphanesinin `Pipeline` sınıfı kritik bir tasarım kararıdır. Standart `scikit-learn` pipeline yapısı eğitim sırasında sentetik örnek üreten `SMOTE` adımını desteklemez. `ImbPipeline` kullanılması, sentetik örneklerin yalnızca eğitim katmanlarında üretilmesini sağlayarak doğrulama katlarına veri sızıntısını önler.

### 3.4 UML Kullanım Durumu Diyagramı

Sistemin üç ana aktörü ile çok dilli kod tarama, Git analizi, SHAP, What-If, eşik kalibrasyonu ve Eşik Üstü CSV indirme kullanım durumları arasındaki ilişkiler Şekil 1'de gösterilmektedir.

**Şekil 1:** Revcode UML Kullanım Durumu Diyagramı.

### 3.5 UML Bileşen Diyagramı

Sistemin dört katmanlı bileşen mimarisi ve modüller arası bağımlılık yönleri Şekil 2'de sunulmaktadır. Ön yüz bileşenleri doğrudan makine öğrenmesi veya Git modüllerine erişmez; tüm istekler `api/main.py` üzerindeki 16 REST endpoint ve oturum durumunu yöneten `RevcodeStateStore` üzerinden akar.

**Şekil 2:** Revcode UML Bileşen Diyagramı.

### 3.6 UML Sıralama Diyagramı

Bir kullanıcının çok dilli kaynak kodunu veya Git deposunu taratıp birleşik risk puanlarını alması, ardından riskli bir modülü seçerek yerel SHAP açıklaması, Git Hotspot özeti ve canlı What-If simülasyonu çalıştırması sürecindeki nesne etkileşimleri Şekil 3'te adım adım gösterilmektedir.

**Şekil 3:** Revcode Kod Tarama, SHAP Açıklaması ve What-If Simülasyonu Sıralama Diyagramı.

### 3.7 Veri Modeli ve Kalıcılık Tasarımı

Revcode ağır bir ilişkisel veritabanı kurulumu gerektirmeden hızlı ve taşınabilir çalışacak biçimde iki seviyeli bir veri modeli kullanır:

1. **Disk Kalıcılığı:** Ön eğitimli NASA PROMISE çekirdek modeli `models/pretrained_defect_bundle.joblib` dosyasında serileştirilmiş bir `EngineBundle` nesnesi olarak saklanır. Bu paket eğitilmiş şampiyon pipeline nesnesini, tüm 3 modelin çapraz doğrulama sonuçlarını, out-of-fold tahmin olasılıklarını, özellik medyanlarını, referans veri örneklemini ve global SHAP özetini içerir. Aynı dizindeki `models/model_card.json` dosyası ise modelin okunabilir özet kartını tutar.
2. **Oturum İçi Çalışma Alanı:** Sunucu çalışırken `RevcodeStateStore` nesnesi aktif motor seçimini, karar eşiğini, QA inceleme bütçesini, dil normalizasyonu durumunu, Git füzyon ağırlığını ve aktif çalışma alanındaki ham metrikler ile kalibre edilmiş metrik matrislerini bellekte tutar.

Çekirdek ML modelinin kullandığı 21 statik öznitelik ile birleşik risk katmanının kullandığı 5 Git süreç metriği aşağıdaki tabloda özetlenmiştir:

| Metrik Grubu | Sütunlar | Ölçtüğü Yazılım Özelliği |
| :--- | :--- | :--- |
| McCabe Boyut ve Karmaşıklık | `loc`, `v(g)`, `ev(g)`, `iv(g)`, `branchCount` | Toplam satır, bağımsız kontrol akışı yolları, temel ve tasarım karmaşıklığı ile dal sayısı |
| Halstead Temel Sayımları | `uniq_Op`, `uniq_Opnd`, `total_Op`, `total_Opnd`, `n` | Tekil ve toplam operatör ile operand sayıları ve program uzunluğu |
| Halstead Türetilmiş Metrikler | `v`, `l`, `d`, `i`, `e`, `b`, `t` | Program hacmi, seviyesi, zorluk derecesi, zeka içeriği, geliştirme eforu, tahmini hata ve süre |
| Satır Dağılımı | `lOCode`, `lOComment`, `lOBlank`, `lOCodeAndComment` | Çalıştırılabilir kod, yorum, boş satır ve karma satır sayıları |
| Git Süreç Metrikleri | `commit_count`, `unique_authors`, `churn_lines`, `recent_commits_30d`, `days_since_last_commit` | Değişiklik sıklığı, dosyaya dokunan geliştirici sayısı, eklenen ve silinen satır toplamı ile değişim tazeliği |

---

## 4. Uygulama Geliştirme

### 4.1 Geliştirme Ortamı

Uygulama Windows işletim sistemi üzerinde Python 3.13.11 ortamı, Git 2.49.0 ve Node.js çalışma zamanı kullanılarak geliştirilmiştir. Arka uç bağımlılıkları `requirements.txt` dosyasında, ön yüz bağımlılıkları ise `frontend/package.json` dosyasında sabitlenmiştir. Yerel çalıştırma sırasında ön yüz `npm run build` komutuyla derlenip `frontend/dist` dizinine aktarılır; ardından `python -m uvicorn api.main:app --host 127.0.0.1 --port 8000` komutuyla hem API hem de kullanıcı arayüzü tek süreçte ayağa kaldırılır.

### 4.2 Proje Klasör Yapısı

Kod tabanı, eğitim betiklerini, çekirdek analiz ve ML modüllerini, API katmanını, React ön yüzünü ve test paketini birbirinden ayıracak biçimde düzenlenmiştir:

```text
software_error_prediction_system/
├── api/
│   └── main.py                         # FastAPI 16 REST endpoint ve durum yöneticisi
├── src/
│   ├── data_loader.py                  # CSV temizleme, şema eşleme ve sentetik veri
│   ├── modeling.py                     # SMOTE pipeline, 5-katlı CV ve efor analizi
│   ├── explainability.py               # SHAP, What-If ve Eşik Üstü öncelik tablosu
│   ├── code_analyzer.py                # 12 dilde Radon/Lizard/Pygments ve dil kalibrasyonu
│   ├── git_analyzer.py                 # git log --numstat süreç metrikleri ve Hotspot füzyonu
│   ├── project_scanner.py              # Çok dilli dosya, ZIP ve Git depo tarayıcısı
│   └── pretrained.py                   # EngineBundle paketi yükleme ve oluşturma
├── scripts/
│   ├── train_pretrained_model.py       # OpenML NASA PROMISE çevrimdışı eğitim betiği
│   └── generate_uml_diagrams.py        # Rapor UML diyagram üreticisi
├── models/
│   ├── pretrained_defect_bundle.joblib # Ön eğitimli çekirdek model paketi, 6.06 MB
│   └── model_card.json                 # Model kartı ve kıyaslama metrikleri
├── presentation/
│   ├── revcode_deck.html               # 16:9 etkileşimli HTML sunumu
│   └── script.md                       # Sunum konuşma metni ve süre planı
├── frontend/
│   ├── package.json                    # React 19, TypeScript, Tailwind CSS v4, Recharts
│   └── src/
│       ├── api.ts                      # Tiplenmiş REST istemci fonksiyonları
│       ├── types.ts                    # TypeScript arayüz tanımları
│       ├── App.tsx                     # Ana kabuk ve görünüm yönlendirmesi
│       └── components/
│           ├── Navbar.tsx              # Üst gezinme ve aktif motor göstergesi
│           ├── AnalyzeView.tsx         # Çok dilli kod, Git deposu ve CSV yükleme ekranı
│           ├── ModulesView.tsx         # Dil filtresi, Hotspot, SHAP, What-If ve CSV indirme
│           ├── EngineView.tsx          # Kalibrasyon, hata matrisi ve efor grafiği
│           ├── StudioView.tsx          # Özel veriyle model eğitimi ekranı
│           └── RiskBadge.tsx           # Risk seviyesi rozet bileşeni
├── tests/
│   └── test_pipeline.py                # 12 birim ve API entegrasyon testi
└── requirements.txt                    # Python bağımlılık listesi
```

### 4.3 Temel Algoritmalar

#### Ön Eğitimli NASA PROMISE Çekirdek Modeli

Çekirdek model, OpenML platformunda barındırılan dört gerçek NASA yazılım projesi birleştirilerek çevrimdışı eğitilmiştir. Bu projeler JM1, KC1, PC1 ve KC2 veri setleridir. Ham derlem toplam 14.625 satırdan oluşur. Shepperd ve diğerlerinin 2013 çalışmasında işaret ettiği üzere NASA veri setlerinde tekrar eden satırlar bulunur. Aynı satırların hem eğitim hem doğrulama katında yer almasını engellemek için 21 öznitelik üzerinde tam tekilleştirme uygulanmış ve veri seti 11.255 benzersiz modüle indirgenmiştir. Bu modüllerin 2.479 tanesi hatalı olup genel hata oranı yüzde 22.03 düzeyindedir.

| NASA Projesi | Yazılım Alanı ve Dil | Ham Satır | Temiz Satır | Hatalı Modül | Hata Oranı |
| :--- | :--- | :--- | :--- | :--- | :--- |
| JM1 | Gerçek Zamanlı Yer Kontrol ve Tahmin Sistemi, C | 10.885 | 8.824 | 2.007 | %22.74 |
| KC1 | Depolama ve Veri Yönetim Yazılımı, C++ | 2.109 | 1.192 | 315 | %26.43 |
| PC1 | Dünya Yörüngesi Uydu Uçuş Yazılımı, C | 1.109 | 948 | 70 | %7.38 |
| KC2 | Bilimsel Veri İşleme Alt Sistemi, C++ | 522 | 369 | 99 | %26.83 |

Tekilleştirilmiş 11.255 modül üzerinde `StandardScaler` ve `SMOTE` adımlarını içeren `ImbPipeline` ile 5 katlı StratifiedKFold çapraz doğrulama çalıştırılmıştır. Sınıf dengesizliği nedeniyle model seçim ölçütü olarak Accuracy yerine PR-AUC temel alınmıştır.

| Model | PR-AUC | ROC-AUC | F1-Score | Recall | Precision | Accuracy |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| Random Forest | 0.4287 | 0.7107 | 0.4400 | 0.4433 | 0.4368 | 0.7515 |
| XGBoost | 0.4226 | 0.7003 | 0.3828 | 0.3223 | 0.4711 | 0.7710 |
| Logistic Regression | 0.4153 | 0.6959 | 0.4394 | 0.5224 | 0.3792 | 0.7064 |

Random Forest modeli 0.4287 PR-AUC ve 0.7107 ROC-AUC değerleriyle en dengeli sıralama başarımını göstermiş ve aktif şampiyon motor olarak paketlenmiştir. Varsayılan 0.50 karar eşiğinde out-of-fold hata matrisi 7.359 doğru negatif, 1.417 yanlış pozitif, 1.380 yanlış negatif ve 1.099 doğru pozitif olarak hesaplanmıştır.

#### Efor Odaklı Yakalama Analizi

Yazılım kalite güvencesinde kritik soru, incelenen ilk yüzde k modül içinde gerçek hataların ne kadarının yakalandığıdır. NASA çekirdek modeli out-of-fold tahminlerinde şu sonuçları üretir:

- En riskli yüzde 10'luk dilim incelendiğinde toplam hataların **yüzde 24.1** kadarı yakalanır.
- En riskli yüzde 20'lik dilim incelendiğinde toplam hataların **yüzde 40.5** kadarı yakalanır; bu değer rastgele incelemeye kıyasla **2.03x** kaldıraç sağlar.
- En riskli yüzde 30'luk dilim incelendiğinde toplam hataların **yüzde 53.4** kadarı yakalanır.

#### Çok Dilli Statik Analiz ve Dil Yoğunluk Normalizasyonu

Karma dilli projelerde aynı iş mantığı C++, Java veya C# gibi dillerde süslü parantezler, sınıf şablonları ve açık tip bildirimleri nedeniyle Python veya Ruby gibi dillere kıyasla daha fazla satır ve token üretir. Nanz ve Furia'nın 2015 tarihli Rosetta Code çalışması ile Capers Jones'un *Applied Software Measurement* kitabındaki İşlev Noktası başına kod satırı tabloları bu farkı ampirik olarak ortaya koymaktadır.

Ham `LOC/FP` oranlarını doğrudan bölmek düşük seviyeli C kodlarını aşırı bastıracağından, Revcode içinde yumuşatılmış karekök ölçeği `sqrt(LOC_FP / 21.0)` kullanılmıştır. Böylece Python `1.00`, JavaScript `1.07`, TypeScript `1.23`, Rust `1.33`, Go `1.38`, C++ `1.59`, Java `1.59`, C# `1.62` ve C `1.69` yoğunluk katsayısıyla dengelenir. Boyut ve Halstead hacim metrikleri (`loc`, `lOCode`, `n`, `v`, `e`, `b`, `t`) bu katsayıya bölünürken, dilden bağımsız mantıksal akış karmaşıklığını temsil eden `v(g)`, `ev(g)`, `iv(g)` ve `branchCount` değerleri olduğu gibi korunur. Ayrıca her dosyanın kendi dil grubu içindeki göreceli yüzdelik sırası hesaplanır.

#### Git Süreç Metrikleri ve Hotspot Füzyonu

Nagappan ve Ball'un 2005 tarihli kod sirkülasyonu araştırmasına dayanarak `src/git_analyzer.py` modülü proje dizininde `git log -n400 --no-merges --numstat` komutunu çalıştırır. Her dosya için toplam commit sayısı, tekil yazar sayısı, toplam eklenen ve silinen satır sirkülasyonu, son 30 gündeki commit yoğunluğu ve son değişikliğin üzerinden geçen gün sayısı çıkarılır. Bu beş ölçüm logaritmik ve üstel sönümleme fonksiyonlarıyla `0` ile `1` aralığına normalize edilerek ağırlıklı bir Git süreç risk olasılığına dönüştürülür.

Git geçmişi bulunan modüllerde nihai risk skoru varsayılan olarak yüzde 72 Statik ML olasılığı ile yüzde 28 Git süreç olasılığının birleşimiyle elde edilir. En az 10 commit ve 280 satır sirkülasyona ulaşan veya süreç riski yüzde 62'yi aşan dosyalar arayüzde **Git Hotspot** olarak işaretlenir. Git geçmişi olmayan dosyalarda herhangi bir yapay ceza uygulanmaz ve doğrudan saf Statik ML olasılığı kullanılır.

#### SHAP Açıklanabilirliği ve What-If Simülasyonu

Revcode, ağaç tabanlı modeller için `TreeExplainer`, doğrusal model için `LinearExplainer` kullanır. NASA çekirdek modelinde en belirleyici ilk beş global SHAP metriği sırasıyla `loc` 0.0531, `iv(g)` 0.0414, `lOBlank` 0.0382, `lOCode` 0.0145 ve `uniq_Opnd` 0.0136 değerleridir. What-If simülatörü, seçilen modülün en etkili 5 eylem odaklı metriğini belirler, hatasız modüllerin medyanını hedef referans olarak sunar ve kaydırıcı değişimlerini aktif pipeline ile Git füzyon katmanından geçirerek anlık risk farkını döndürür.

### 4.4 API ve Modül Yapısı

FastAPI uygulamasında yer alan 16 REST endpoint'in görev dağılımı aşağıda verilmiştir:

| HTTP Metodu ve Yol | Görev |
| :--- | :--- |
| `GET /api/health` | Servis sağlık durumunu ve marka bilgisini döndürür. |
| `GET /api/engine` | Aktif motorun kıyaslama tablosunu, hata matrisini, efor eğrisini, desteklenen uzantıları ve global SHAP özetini verir. |
| `PATCH /api/settings` | Karar eşiğini, QA bütçesini, aktif motoru, dil normalizasyonunu veya Git ağırlığını günceller ve çalışma alanını yeniden puanlar. |
| `GET /api/workspace` | Aktif çalışma alanındaki sıralı modül listesini, dil dağılımını, Eşik Üstü sayısını ve Hotspot özetini döndürür. |
| `DELETE /api/workspace` | Aktif analiz çalışma alanını temizler. |
| `POST /api/analyze/sample-project` | Yerleşik 6 modüllü örnek Python projesini tarayıp puanlar. |
| `POST /api/analyze/sample-polyglot` | Yerleşik 8 modüllü, 5 dilli ve Git geçmişli örnek projeyi tarayıp puanlar. |
| `POST /api/analyze/git` | Uzak HTTPS Git deposunu veya yerel proje klasörünü çok dilli AST ve `git log` geçmişiyle analiz eder. |
| `POST /api/analyze/sample-csv` | Yerleşik 60 modüllü örnek metrik CSV verisini puanlar. |
| `POST /api/analyze/code` | Yüklenen 12 dildeki kaynak kod dosyalarını veya `.zip` arşivini tarayıp risk tahminlerini üretir. |
| `POST /api/analyze/csv` | Yüklenen metrik CSV dosyasını temizler, şemaya hizalar ve puanlar. |
| `GET /api/workspace/export-csv` | Tüm listeyi veya `only_above_threshold=true` parametresiyle yalnızca Eşik Üstü modülleri CSV olarak indirir. |
| `GET /api/workspace/modules/{row_index}` | Seçilen modülün yerel SHAP katkılarını, dil kalibrasyon bilgisini, Git Hotspot özetini ve What-If sınırlarını döndürür. |
| `POST /api/workspace/what-if` | Değiştirilen metrik değerleriyle yeni birleşik risk olasılığını ve risk seviyesi farkını hesaplar. |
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

İkinci bölüm, `src/code_analyzer.py` içinde diller arası sözdizimsel uzunluk şişkinliğini dengeleyen ancak `v(g)` gibi akış karmaşıklığı metriklerini koruyan dil kalibrasyon fonksiyonudur:

```python
def calibrate_metrics_for_language(
    raw_metrics: Mapping[str, float],
    language: str,
) -> dict[str, float]:
    factor = float(LANGUAGE_VERBOSITY_FACTORS.get(language, 1.0))
    calibrated = {k: float(v) for k, v in raw_metrics.items()}
    if abs(factor - 1.0) < 1e-6:
        return calibrated

    for col in SIZE_SCALED_METRICS:
        if col in calibrated:
            calibrated[col] = round(calibrated[col] / factor, 4)

    sqrt_factor = math.sqrt(factor)
    for col in VOCAB_SCALED_METRICS:
        if col in calibrated:
            calibrated[col] = round(calibrated[col] / sqrt_factor, 4)

    if calibrated.get("d", 0.0) > 0:
        calibrated["i"] = round(calibrated["v"] / calibrated["d"], 2)
    return calibrated
```

Üçüncü bölüm, `src/git_analyzer.py` içinde `git log --numstat` verisinden süreç risk olasılığını ve Hotspot durumunu hesaplayan fonksiyondur:

```python
def compute_git_process_risk(
    commit_count: int,
    unique_authors: int,
    churn_lines: int,
    recent_commits_30d: int,
    days_since_last_commit: float,
) -> tuple[float, bool]:
    if commit_count <= 0:
        return 0.12, False

    commit_norm = float(np.clip(math.log1p(commit_count) / math.log1p(35.0), 0.0, 1.0))
    churn_norm = float(np.clip(math.log1p(churn_lines) / math.log1p(1400.0), 0.0, 1.0))
    author_norm = float(np.clip((unique_authors - 1) / 6.0, 0.0, 1.0))
    recent_norm = float(np.clip(recent_commits_30d / 10.0, 0.0, 1.0))
    recency_decay = float(math.exp(-max(days_since_last_commit, 0.0) / 75.0))

    score = (
        0.06
        + 0.28 * churn_norm
        + 0.25 * commit_norm
        + 0.20 * author_norm
        + 0.13 * recent_norm
        + 0.08 * recency_decay
    )
    prob = float(round(np.clip(score, 0.04, 0.96), 4))
    is_hotspot = bool(
        (commit_count >= 10 and churn_lines >= 280)
        or (recent_commits_30d >= 5 and unique_authors >= 3)
        or prob >= 0.62
    )
    return prob, is_hotspot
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

1. **Birim Testleri:** Veri temizleme, kısmi CSV hizalama, çok dilli AST ve Halstead çıkarımı, dil yoğunluk kalibrasyonu, gerçek Git deposu üzerinde `git log` süreç metrik çıkarımı, SHAP katkı tutarlılığı ve What-If risk düşüşü `pytest` ile izole biçimde test edilir.
2. **API Entegrasyon Testleri:** FastAPI `TestClient` aracıyla sağlık kontrolü, motor telemetrisi, Python ve 5 dilli örnek proje taraması, yerel Git deposu analizi, canlı dil normalizasyonu değişimi, What-If simülasyonu, Eşik Üstü filtrelenmiş CSV dışa aktarma ve Stüdyo özel model eğitimi uçtan uca doğrulanır.
3. **Ön Yüz Derleme ve Canlı Arayüz Doğrulaması:** TypeScript tip denetimi `tsc -b` ve Vite üretim derlemesi `vite build` ile kontrol edilir; canlı sunucu üzerinde tarayıcı akışları doğrulanır.

### 5.2 Birim Testleri

`tests/test_pipeline.py` dosyasında tanımlı birim testleri şunlardır:

- `test_pretrained_real_nasa_bundle_loaded`: Disk üzerindeki `models/pretrained_defect_bundle.joblib` paketinin varlığını, 10.000'den fazla temiz eğitim modülü içerdiğini ve JM1, KC1, PC1, KC2 depolarını kapsadığını doğrular.
- `test_ensure_sample_dataset_and_dirty_csv_cleaning`: `?`, `NaN`, `inf`, `-inf` ve hatalı metin değerleri barındıran kirli CSV verisinin eksiksiz temizlendiğini sınar.
- `test_unlabeled_partial_csv_inference_alignment`: Yalnızca 4 metrik sütunu içeren etiketsiz bir CSV dosyasının 21 sütunluk NASA şemasına hizalandığını ve kalan 17 sütunun medyanlarla doldurulduğunu doğrular.
- `test_multi_file_and_zip_python_scanner`: Yerleşik 6 modüllü proje taramasını, ZIP arşivinde `__pycache__` dizininin dışlanmasını ve sözdizimi hatalı dosyanın güvenli biçimde atlanmasını test eder.
- `test_shap_and_what_if_consistency`: `Logistic Regression`, `Random Forest` ve `XGBoost` modellerinin üçü için parametrik çalışarak toplam 3 ayrı test koşumu üretir; SHAP boyutlarını ve What-If risk düşüşünü kanıtlar.
- `test_threshold_effort_and_radon_analyzer`: Karar eşiği değişiminde Recall davranışını, efor odaklı ilk yüzde 20 yakalama başarımını ve Radon karmaşıklık ölçümünü doğrular.
- `test_polyglot_extraction_and_language_calibration`: C++, TypeScript, Java, Go ve Python dosyalarından 21 PROMISE metriğinin çıkarıldığını; C++ kalibrasyonunda `loc` değerinin dil katsayısıyla düşürülürken `v(g)` karmaşıklığının birebir korunduğunu doğrular.
- `test_git_process_metrics_and_local_repo_scan`: Geçici bir çok yazarlı Git deposu oluşturup gerçek `git init` ve `git commit` adımları çalıştırır; `commit_count`, `unique_authors`, `churn_lines` ve birleşik risk füzyonunu doğrular.

### 5.3 Entegrasyon Testleri

API entegrasyon katmanında iki kapsamlı uçtan uca test yer alır:

1. `test_fastapi_end_to_end_workflow`: Sağlık kontrolü, motor kartı, 6 modüllü proje taraması, yerel SHAP detay sorgusu, What-If simülasyonu, CSV indirme, Stüdyo özel model eğitimi ve şema uyumsuzluğunda NASA çekirdeğine otomatik geri dönüş akışını doğrular.
2. `test_polyglot_and_git_fastapi_endpoints`: `POST /api/analyze/sample-polyglot` ile 5 dilli ve Git geçmişli projenin analizini, `PATCH /api/settings` ile dil normalizasyonu kapatıldığında C++ skorunun ham boyuta göre yükseldiğini, `.cpp`, `.ts` ve `.py` dosyalarının birlikte yüklenmesini, `POST /api/analyze/git` ile mevcut Revcode Git deposunun taranmasını ve `GET /api/workspace/export-csv?only_above_threshold=true` uç noktasının yalnızca `Eşik Üstü` satırları döndürdüğünü doğrular.

### 5.4 Fonksiyonel Test Senaryoları

| Senaryo Kodu | Senaryo Adı | Girdi | Beklenen Sonuç | Durum |
| :--- | :--- | :--- | :--- | :--- |
| TC-01 | Çok Dilli + Git Örnek Taraması | 5 dilde 8 kaynak dosya ve Git geçmişi | 8 modül birleşik riske göre sıralanır, Hotspot rozetleri görünür | Başarılı |
| TC-02 | Dil Normalizasyonu Değişimi | `language_normalization` değerinin kapatılması | Uzun dillerin boyut etkisi artar, çalışma alanı anında yeniden puanlanır | Başarılı |
| TC-03 | Gerçek Yerel Git Deposu Analizi | Mevcut Python ve TypeScript Revcode deposu | Tüm kaynak dosyalar ve gerçek `git log` metrikleri birlikte çıkarılır | Başarılı |
| TC-04 | Bozuk Dosyalı ZIP Yükleme | Geçerli kod, `__pycache__` ve bozuk dosya içeren ZIP | Geçerli dosya puanlanır, bozuk dosya atlananlar listesinde raporlanır | Başarılı |
| TC-05 | Kirli ve Kısmi CSV Puanlama | `?`, `NaN`, `inf` ve 4 PROMISE sütunlu CSV | Hatalı hücreler temizlenir, 17 eksik sütun medyanla doldurulur | Başarılı |
| TC-06 | Canlı What-If Simülasyonu | Riskli modül metriklerinin temiz medyana çekilmesi | Yeni risk olasılığı ve puan düşüşü anlık hesaplanır | Başarılı |
| TC-07 | Eşik Üstü Filtreli CSV İndirme | Eşiğin 0.35 yapılması ve Eşik Üstü CSV indirilmesi | İndirilen tabloda yalnızca `Eşik Üstü` etiketli modüller yer alır | Başarılı |
| TC-08 | Stüdyo Eğitimi ve Güvenli Geçiş | Özel sütunlu CSV eğitimi sonrası kaynak kod yükleme | Özel model eğitilir, kod taramasında NASA motoruna güvenli geçiş yapılır | Başarılı |

### 5.5 Test Sonuçları

Otomatik test paketi ve derleme kontrollerinin tamamı hatasız tamamlanmıştır:

- **Pytest Sonucu:** `pytest -v tests/test_pipeline.py` komutu çalıştırılmış ve parametrik testlerle birlikte toplam **12 testin 12'si de PASSED** sonucunu vermiştir.
- **Ön Yüz Derleme Sonucu:** `npm run build` komutuyla yürütülen TypeScript tip denetimi ve Vite üretim paketlemesi sıfır hata ile tamamlanmıştır.
- **Canlı Tarayıcı Denetimi:** `http://localhost:8000` adresinde çalışan uygulama üzerinde çok dilli analiz, Git deposu tarama, dil normalizasyonu, Eşik Üstü CSV indirme ve What-If akışları doğrulanmıştır.

### 5.6 Tespit Edilen ve Giderilen Hatalar

Geliştirme ve test sürecinde altı somut teknik hata tespit edilmiş ve kalıcı biçimde çözülmüştür:

1. **XGBoost 3.0.5 ile SHAP 0.47.2 `base_score` Uyumsuzluğu:** XGBoost 3.x sürümlerinde model JSON çıktısındaki `base_score` alanı köşeli parantezli metin biçiminde döndüğü için `shap.TreeExplainer` nesnesi `ValueError` üretmiştir. `src/explainability.py` içine XGBoost'un yerleşik `pred_contribs=True` tam TreeSHAP motoruna otomatik geçiş yapan yedek yol eklenmiştir.
2. **OpenML NASA Veri Seti Kolon Adı Farklılığı:** JM1, KC1 ve PC1 veri setlerinde 16. sütun `locCodeAndComment` biçiminde yazılırken standart PROMISE şeması `lOCodeAndComment` adını kullanır; PC1 büyük harfli Halstead sütunları, KC2 ise `problems` hedef sütununu içerir. Bu farklılıklar `PROMISE_COLUMN_ALIASES` eşleme sözlüğüyle giderilmiştir.
3. **JM1 Veri Setindeki Mükerrer Satır Kaynaklı Veri Sızıntısı:** Ham derlemdeki 14.625 satırda birebir aynı özellik vektörüne sahip kopyalar tespit edilmiş, çapraz doğrulama öncesinde 21 öznitelik üzerinde tekilleştirme uygulanarak 11.255 benzersiz modül bırakılmıştır.
4. **Karar Eşiği Değişiminin Modül Kartlarına Yansımaması:** Arka uç her eşik değişiminde `flagged_at_threshold` alanını güncellediği halde Modüller arayüzünün bu alanı kart üzerinde göstermediği belirlenmiştir. `ModulesView.tsx` güncellenerek her modül kartına dinamik `Eşik Üstü` ve `Temiz` rozetleri, üst çubuğa ise Eşik Üstü filtresi ve yalnızca eşik üstünü indiren ikinci CSV butonu eklenmiştir.
5. **Pandas Tip Dönüşümü `FutureWarning` Uyarısı:** Eksik belirteçlerin `.replace()` ile dönüştürülmesi Pandas 2.x sürümlerinde uyarı ürettiği için `.where()` tabanlı açık maskeleme mantığına geçilmiştir.
6. **Özel Şemalı Modelde Kod Tarama Uyumsuzluğu:** Stüdyo'da PROMISE dışı özel sütunlarla eğitilen bir model aktifken kaynak kod tarandığında oluşabilecek sütun uyuşmazlığı, yüzde 50 örtüşme kontrolü ve NASA çekirdeğine otomatik geri dönüş mekanizmasıyla çözülmüştür.

---

## 6. Sonuç ve Değerlendirme

### 6.1 Gerçekleştirilen Gereksinimler

Proje kapsamında belirlenen tüm zorunlu ve geliştirilmiş gereksinimler eksiksiz biçimde hayata geçirilmiştir. Revcode, gerçek NASA PROMISE projeleriyle önceden eğitilmiş bir çekirdek motorla açılış anında hazırdır. 12 programlama dilindeki kaynak dosyalarını, ZIP arşivlerini, uzak veya yerel Git depolarını ve metrik CSV tablolarını doğrudan analiz edebilir. Diller arası uzunluk farkını literatür destekli yoğunluk katsayılarıyla dengeler, Git süreç geçmişini statik ML olasılığıyla birleştirir, SHAP ve What-If simülatörüyle eyleme dönük açıklamalar sunar ve QA ekipleri için Eşik Üstü odaklı CSV çıktıları üretir. Tüm sistem 12 otomatik testle doğrulanmıştır.

### 6.2 Proje Kapsamında Karşılaşılan Sorunlar

Geliştirme sürecinde dört temel mühendislik zorluğuyla karşılaşılmıştır. İlk zorluk, akademik NASA veri setlerinin C ve C++ fonksiyonlarından derlenmiş olması nedeniyle Python, TypeScript, Java ve Go gibi farklı sözdizimi yoğunluğuna sahip dillerle adil biçimde eşleştirilmesidir. İkinci zorluk, standart ZIP indirmelerinde `.git` geçmişinin bulunmaması nedeniyle süreç metriklerinin nasıl toplanacağıdır. Üçüncü zorluk, hata veri setlerindeki sınıf dengesizliğinin yönetilmesidir. Dördüncü zorluk ise güncel Python 3.13 ekosisteminde `xgboost`, `shap` ve çok dilli ayrıştırıcı kütüphanelerinin kararlı biçimde entegre edilmesidir.

### 6.3 Kullanılan Çözüm Yaklaşımları

Çok dilli analiz için Python'da Radon, diğer 11 dilde ise Lizard ve Pygments tabanlı ortak bir 21 metrik çıkarım hattı kurulmuş; diller arası şablon şişkinliği Capers Jones ve Rosetta Code çalışmalarına dayanan yumuşatılmış karekök katsayılarıyla dengelenmiştir. Git süreç metrikleri için arayüze doğrudan GitHub/GitLab URL ve yerel Git klasörü tarama kipi eklenmiş, böylece `git log --numstat` üzerinden gerçek commit, yazar ve kod sirkülasyonu verisi çekilmiştir. Sınıf dengesizliği ise yalnızca eğitim katmanlarında çalışan SMOTE pipeline yapısı ve PR-AUC odaklı model seçimiyle çözülmüştür.

### 6.4 Projenin Sınırlılıkları

Revcode'un dürüst biçimde dikkate alınması gereken üç temel sınırlılığı vardır:

1. **Çekirdek Modelin Eğitim Alanı:** Dil yoğunluk normalizasyonu ve Git süreç füzyonu eklenmiş olsa da, alttaki Random Forest ağırlıkları C ve C++ tabanlı NASA havacılık modülleri üzerinde eğitilmiştir. Bu nedenle üretilen yüzdeler kesin hata garantisinden ziyade inceleme önceliğini belirleyen göreceli risk skoru olarak yorumlanmalıdır.
2. **Dışsal Ağırlıklı Git Füzyonu:** NASA PROMISE veri setlerinde Git geçmişi sütunları yer almadığından, statik ML skoru ile Git süreç riski tek bir ortak ağaç modelinde değil, karar katmanında ağırlıklı birleşimle harmanlanmaktadır.
3. **Oturum Belleğine Bağımlı Durum:** Çalışma alanı ve Stüdyo'da eğitilen özel modeller sunucu belleğinde tutulur; sunucu yeniden başlatıldığında oturum verileri sıfırlanır ve yalnızca ön eğitimli NASA paketi diskten yüklenir.

### 6.5 Gelecekte Yapılabilecek İyileştirmeler

Revcode'un sonraki geliştirme fazlarında şu adımlar planlanmaktadır:

- **Çok Dilli ve Git Etiketli Birleşik Eğitim Külliyatı:** Açık kaynaklı Python, TypeScript, Java, Go ve C++ depolarından gerçek hata düzeltme commit'leri toplanarak hem 21 statik metriği hem de 5 Git süreç metriğini tek bir birleşik model içinde eğiten yeni nesil çekirdek motor geliştirilebilir.
- **CI/CD Pull Request Kalite Kapısı:** GitHub Actions ve GitLab CI iş akışlarına bağlanan bir bot ile her kod birleştirme isteğinde yalnızca değişen dosyaların birleşik risk farkı otomatik yorum olarak paylaşılabilir.
- **PostgreSQL Zaman Serisi Takibi:** Analiz sonuçları kalıcı veritabanında saklanarak bir projenin sürümler boyunca teknik borç ve Hotspot evrimi izlenebilir.

---

## 7. Kaynakça

### Akademik Yayınlar

1. Breiman, L. (2001). Random Forests. *Machine Learning*, 45(1), 5-32. DOI: https://doi.org/10.1023/A:1010933404324
2. Chawla, N. V., Bowyer, K. W., Hall, L. O., & Kegelmeyer, W. P. (2002). SMOTE: Synthetic Minority Over-sampling Technique. *Journal of Artificial Intelligence Research*, 16, 321-357. DOI: https://doi.org/10.1613/jair.953
3. Chen, T., & Guestrin, C. (2016). XGBoost: A Scalable Tree Boosting System. *Proceedings of the 22nd ACM SIGKDD International Conference on Knowledge Discovery and Data Mining*, 785-794. DOI: https://doi.org/10.1145/2939672.2939785
4. Halstead, M. H. (1977). *Elements of Software Science*. New York: Elsevier North-Holland. ISBN: 978-0444002051
5. Jones, C. (2008). *Applied Software Measurement: Global Analysis of Productivity and Quality* (3rd ed.). New York: McGraw-Hill. ISBN: 978-0071502443
6. Lundberg, S. M., & Lee, S.-I. (2017). A Unified Approach to Interpreting Model Predictions. *Advances in Neural Information Processing Systems 30*, 4766-4777.
7. McCabe, T. J. (1976). A Complexity Measure. *IEEE Transactions on Software Engineering*, SE-2(4), 308-320. DOI: https://doi.org/10.1109/TSE.1976.233837
8. Menzies, T., Greenwald, J., & Frank, A. (2007). Data Mining Static Code Attributes to Learn Defect Predictors. *IEEE Transactions on Software Engineering*, 33(1), 2-13. DOI: https://doi.org/10.1109/TSE.2007.256941
9. Nagappan, N., & Ball, T. (2005). Use of Relative Code Churn Measures to Predict System Defect Density. *Proceedings of the 27th International Conference on Software Engineering*, 284-292. DOI: https://doi.org/10.1145/1062455.1062514
10. Nanz, S., & Furia, C. A. (2015). A Comparative Study of Programming Languages in Rosetta Code. *Proceedings of the 37th IEEE/ACM International Conference on Software Engineering*, 778-788. DOI: https://doi.org/10.1109/ICSE.2015.90
11. Shepperd, M., Song, Q., Sun, Z., & Mair, C. (2013). Data Quality: Some Comments on the NASA Software Defect Datasets. *IEEE Transactions on Software Engineering*, 39(9), 1208-1215. DOI: https://doi.org/10.1109/TSE.2013.11

### Veri Setleri ve Teknik Dokümantasyonlar

12. OpenML NASA PROMISE Yazılım Hata Veri Setleri: JM1 (ID 1053), KC2 (ID 1063), KC1 (ID 1067), PC1 (ID 1068). https://www.openml.org/
13. FastAPI Resmi Dokümantasyonu. https://fastapi.tiangolo.com/
14. scikit-learn Resmi Dokümantasyonu. https://scikit-learn.org/stable/
15. imbalanced-learn Resmi Dokümantasyonu. https://imbalanced-learn.org/stable/
16. SHAP Kütüphanesi Resmi Dokümantasyonu. https://shap.readthedocs.io/
17. Radon Python Kod Metrikleri Dokümantasyonu. https://radon.readthedocs.io/
18. Lizard Çok Dilli Karmaşıklık Analizörü. https://github.com/terryyin/lizard
19. Pygments Sözcük Çözümleyici Dokümantasyonu. https://pygments.org/docs/
20. Git `git-log` Resmi Komut Referansı. https://git-scm.com/docs/git-log
21. React Resmi Dokümantasyonu. https://react.dev/
