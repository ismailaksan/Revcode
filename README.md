# Revcode — Code Risk & Refactoring Intelligence

**Revcode**, kaynak kod dosyalarından (`.py`, `.zip`) ve yazılım metrik tablolarından (`.csv`) modül düzeyinde hata riskini tahmin eden, her tahmini **SHAP** ile açıklayan, canlı **What-If Refactoring** simülasyonu sunan ve QA inceleme eforunu optimize eden (*Effort-Aware Top-k%*) tam yığın (full-stack) yazılım zekâsı platformudur.

---

## Mimari

```text
revcode/
├── api/
│   └── main.py                          # FastAPI REST servisi + SPA sunucusu
├── frontend/                            # React 19 + TypeScript + Vite + Tailwind CSS + Framer Motion + Recharts
│   ├── public/
│   │   ├── revcode-mark.png             # Şeffaf Revcode marka logosu
│   │   └── revcode-badge.png            # Favicon & rozet ikonu
│   └── src/
│       ├── components/                  # Navbar, AnalyzeView, ModulesView, EngineView, StudioView
│       ├── api.ts
│       ├── types.ts
│       └── App.tsx
├── models/
│   ├── pretrained_defect_bundle.joblib  # 11.255 tekilleştirilmiş gerçek NASA PROMISE modülüyle eğitilmiş motor
│   └── model_card.json                  # Eğitim külliyatı (JM1, KC1, PC1, KC2) ve çapraz doğrulama raporu
├── scripts/
│   ├── train_pretrained_model.py        # OpenML gerçek NASA PROMISE çevrimdışı eğitim betiği
│   └── process_logo.py                  # Logo alfa kanalı çıkarıcı
├── src/
│   ├── data_loader.py                   # Etiketli ve etiketsiz CSV doğrulama, temizleme, şema hizalama
│   ├── project_scanner.py               # Çoklu .py ve .zip bellek-içi AST/Radon tarayıcısı
│   ├── code_analyzer.py                 # Tekil Python dosyası 21 PROMISE metriği ve MI çıkarıcı
│   ├── modeling.py                      # Sızıntısız imblearn Pipeline, StratifiedKFold, Lift/Gain analitiği
│   ├── explainability.py                # Global/Local SHAP ve What-If simülasyon motoru
│   └── pretrained.py                    # Hazır model paketi yöneticisi
└── tests/
    └── test_pipeline.py                 # ML çekirdeği, kod tarayıcı ve FastAPI uç noktaları için pytest paketi
```

---

## Öne Çıkan Özellikler

- **Sıfır Beklemeli Hazır Çekirdek Motor (`NASA Core`):** OpenML üzerinden gerçek NASA yazılımları (`JM1`, `KC1`, `PC1`, `KC2`) birleştirilip tekilleştirilerek (**11.255** modül, 21 McCabe & Halstead metriği) eğitilmiş hazır modelle anında tahmin üretir.
- **Çift Girişli Analiz (`Analiz`):** Tek veya çoklu `.py` dosyalarını, tüm proje `.zip` arşivini ya da etiketsiz `.csv` metrik tablolarını sürükle-bırak ile tarar.
- **SHAP & Canlı What-If Refactoring (`Modüller`):** Seçilen modülün riskini tetikleyen metrikleri açıklar; 5 kaydırıcıyla kod karmaşıklığı düşürüldüğünde hata olasılığının anlık düşüşünü simüle eder ve Excel uyumlu QA CSV listesi indirir.
- **Efor Odaklı Kalibrasyon (`Model & Kalibrasyon`):** Karar eşiği (`Threshold`) ve QA inceleme bütçesi (`Top-%k`) kaydırıcılarıyla kaçan hata (`FN`) / yanlış alarm (`FP`) dengesini ve kümülatif hata yakalama (`Lift`) eğrisini canlı yönetir.
- **Özel Model Kalibrasyonu (`Stüdyo`):** Kurumsal ekipler kendi etiketli geçmiş CSV verilerini yükleyerek özel bir model eğitebilir ve aktif tahmin motorunu tek tıkla değiştirebilir.

---

## Çalıştırma

### Tek Komutla Başlatma (Önerilen — Derlenmiş Arayüz + FastAPI)
```powershell
python -m uvicorn api.main:app --host 127.0.0.1 --port 8000
```
Tarayıcıda `http://localhost:8000` adresini açın (veya `start_revcode.bat` dosyasına çift tıklayın).

### Geliştirme Modu (Hot-Reload)
```powershell
# Terminal 1 — FastAPI Backend (Port 8000)
python -m uvicorn api.main:app --reload --port 8000

# Terminal 2 — Vite React Frontend (Port 5173 -> /api proxy)
cd frontend
npm run dev
```

### Testleri Çalıştırma
```powershell
pytest -v
```
