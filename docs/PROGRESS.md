# SecureCam AI — İlerleme kaydı

## 6 Aralık 2026 — Aşama 0

Teknik rehber kök dizindeki özgün konumunda korundu. Başlangıçta yalnızca rehberi içeren dizinde `main` dalıyla yerel Git deposu başlatıldı. Servis ve test iskeleti, PowerShell kurulum komutları, kimlik bilgisi alanları boş bırakılan `.env.example` ve Git dışlama kuralları eklendi.

### Geliştirme ortamı

| Bileşen | Doğrulanan sonuç |
| --- | --- |
| Python | `python` 3.13.0, proje `.venv` ortamı 3.11.9 |
| Python Launcher | 3.13.0. `py -0p` doğrulamasında Python 3.13 ve 3.11 listelendi. |
| pip | PATH üzerinde 24.2, proje `.venv` ortamında 24.0 |
| Git | 2.56.0.windows.1 |
| PlatformIO | Core 6.2.0, VS Code eklentisi 3.3.4. Core kullanıcı dizinindeki PlatformIO ortamında. |
| 8000 ve 8001 | Başlangıçta boştu. HTTP testi bittikten sonra iki port için de yerel TCP veya UDP kaydı görülmedi. |

İlk korumalı oturumda `py` Python kurulumlarını listeleyemedi ve VS Code CLI günlük klasörüne yazarken `EPERM` bildirdi. CLI yine de eklenti sürümünü döndürdü. Python Launcher ve PlatformIO Core, izinli doğrulamada çalıştı.

İlk Git deposunu korumalı Windows hesabı oluşturduğu için Git sahiplik hatası verdi. Boş meta veri geçici dizine taşındı ve depo Windows kullanıcı hesabıyla yeniden başlatıldı. `git status` ve örnek yollarla yapılan `.gitignore` kontrolleri geçti. Proje dosyaları henüz ilk commit için bekliyor. Uzak depo tanımlı değil.

### Test kanıtı

| Kontrol | Sonuç |
| --- | --- |
| `.venv\Scripts\python.exe -m pip install -r requirements.txt` | Çıkış kodu `0`. |
| `.venv\Scripts\python.exe -m pip check` | Çıkış kodu `0`. Bağımlılık çakışması yok. |
| `.venv\Scripts\python.exe -m pytest -q -W error` | Çıkış kodu `0`, 1 test geçti. İlk çalıştırmadaki Starlette `TestClient` uyarısı, testin doğrudan HTTPX `ASGITransport` kullanmasıyla giderildi. |
| Uvicorn ile `GET http://127.0.0.1:8000/api/health` | Çıkış kodu `0`, HTTP `200`, `application/json`, `{"ok":true}`. Test sunucusu kapandı. |

## 6 Aralık 2026 — SC-000-FIX

- `GET /api/health`, HTTP `200` ve `{"status":"ok","service":"securecam-ai"}` döndürüyor. Python 3.11.9 ile başlatılan Uvicorn üzerinden gerçek HTTP isteği doğrulandı ve test sunucusu kapatıldı.
- `.venv\Scripts\python.exe -m pytest -v` komutu çıkış kodu `0` ile tamamlandı. `test_health_status_code`, `test_health_response_body` ve `test_unknown_endpoint` geçti.
- `.venv\Scripts\python.exe -m pip check` komutu çıkış kodu `0` ile tamamlandı. FastAPI, Uvicorn, HTTPX ve pytest sürümlerinin `requirements.txt` içinde sabitlendiği ve kurulumla eşleştiği doğrulandı.
- Portlar test öncesinde boştu. Kapanış sonrasında 8000 için yalnızca geçici TCP `TIME_WAIT` kaydı görüldü. 8000 ve 8001 üzerinde dinleyen servis bulunmadı.
- Teknik rehberin `docs/` altındaki kopyası kökteki özgün dosyayla bayt düzeyinde eşleşiyor. README, yeni sağlık yanıtını ve test komutunu içeriyor.
- İlk commit öncesinde projeye ait 24 dosya sır kalıpları açısından tarandı ve eşleşme bulunmadı. `.env.example` içindeki kimlik bilgisi alanları boş. `git check-ignore`, yerel ortam, firmware sır dosyası, önbellekler, derleme çıktıları, veritabanları, model ağırlıkları, kamera görüntüleri ve günlükler için örnek yolları doğruladı.
- GitHub CLI (`gh`) bulunamadı. Hesap, uzak depo ve push doğrulaması GitHub CLI kurulumu ve `kaanayhn` hesabıyla oturum açılana kadar bekliyor.

Aşama 0, `e9a5c828e09d061f2da0ca666862d9edcca8df32` commit'iyle teknik mimar tarafından onaylandı.

## 6 Aralık 2026 — SC-001 / Aşama 1

- ESP32 simülatörü, PC uygulamasından ayrı olarak `127.0.0.1:8001` üzerinde çalışıyor. Cihaz API'si ve yerel `/sim/` kontrolleri `X-Device-Key` ile korunuyor. İstemci ve simülatör, cihaz API'si için ortak Pydantic modelleri kullanıyor.
- Simülatörün tek olay döngüsünde çalışan durum makinesi, monotonic saat ve lifespan içinde yönetilen zamanlayıcı kullanıyor. Varsayılan heartbeat süresi 15 sn, alarm süresi 5 sn, PIR ısınması 10 sn ve PIR cooldown süresi 30 sn. Son 1024 kabul edilen olay kimliği bellekte tutuluyor.
- PC cihaz istemcisi HTTPX ile sağlık, durum, görüntü, heartbeat ve kontrol işlemlerini yapıyor. Sentetik 640×480 kamera kaynağı, donanımsız test için bellekte JPEG üretiyor. İstemci JPEG'i gerçekten çözümlüyor.
- Python 3.11.9 ortamında FastAPI 0.165.2, Uvicorn 0.55.0, HTTPX 0.29.0 ve pytest 9.2.0 kullanıldı. Pillow 13.0.0 görüntü üretimi ve çözümlemesi için eklendi. Ortak şemalarda doğrudan kullanılan Pydantic, ortamda bulunan 2.14.4 sürümüne sabitlendi.

| Doğrulama | Sonuç | Kanıt |
| --- | --- | --- |
| Otomatik testler | PASS | `.venv\Scripts\python.exe -m pytest -v -rP` çıkış kodu `0`. 56 test, 20,35 sn. Aşama 0'ın üç testi dahil. |
| Bağımlılıklar | PASS | `.venv\Scripts\python.exe -m pip check` çıkış kodu `0`. Altı sabit sürüm kurulu paketlerle eşleşti. |
| Gerçek HTTP cihaz akışı | PASS | Health ve başlangıç durumu, 9989 baytlık 640×480 JPEG, ARM, heartbeat, AI_ACTIVE, alarm, SILENCE ve tekrarlı olay doğrulandı. |
| Heartbeat düşüşü | PASS | Son gerçek HTTP heartbeat isteğinin başlangıcından itibaren **15,016 sn** sonra STANDALONE gözlemlendi. Armed durumu korundu. |
| Alarm ve PIR | PASS | Gerçek HTTP akışında PIR yükselen kenarı alarmı başlattı ve DISARM durdurdu. Kontrollü saatle 5 sn otomatik kapanma, 10 sn ısınma, 30 sn cooldown, AI modunda PIR engeli ve eşzamanlı tekrarlar doğrulandı. |
| Arıza ve kapanış | PASS | HTTP 503, geçersiz JPEG, gecikmeye bağlı timeout, normal moda dönüş ve simülatör kapatıldığında offline hatası doğrulandı. PC sağlık uç noktası çalışmaya devam etti. 8000 ve 8001'de dinleyici kalmadı. |
| Git ve sır denetimi | PASS | `git diff --check` geçti. Kimlik bilgisi alanları boş ve kritik yollar Git dışında. Teknik rehberler onaylı commit ile aynı. |
| Fiziksel ESP32-S3, PIR ve kamera | BLOCKED | Donanım henüz mevcut değil. PIR ve kamera senaryoları simülatörde doğrulandı. |
| GitHub bağlantısı | BLOCKED | Kullanıcı kararıyla ertelendi. |

Teknik mimar Aşama 1'i onayladı. SC-002 başlangıcında Python 3.11.9 ile 56 test yeniden geçti ve `pip check` bağımlılık sorunu bildirmedi. Webcam donanım entegrasyonu Aşama 2 kapsamındadır.

## 6 Aralık 2026 — SC-002 / Aşama 2

Aşama 1, önceki aşamanın 17 doğrulanmış dosyasıyla `73302713dd206f777f629a72cdc793a6faee5083` commit'ine kaydedildi. Mesaj `feat: implement ESP32 device simulator`. Commit sonrasında çalışma ağacı temizdi.

- Kamera kaynakları mevcut JPEG arayüzünü kullanıyor. OpenCV, kareyi BGR olarak çözüyor. Motor YOLO11n çıktısını sınıf ve güven eşiğine göre filtreliyor, polygonun içini ve sınırını test ediyor, 3 ardışık kare ile 30 saniyelik cooldown uyguluyor ve görüntünün ayrı bir kopyasını işaretliyor. Cooldown içindeki kareler sonraki doğrulamaya sayılmıyor.
- Model `storage/models/yolo11n.pt` yolunda. SHA-256 `0ebbc80d4a7680d14987a577cd21342b65ecfd94632bd9a8da63ae6417644ee1`. Python 3.11.9, PyTorch `2.10.0+cu128`, torchvision `0.25.0+cu128`, Ultralytics `8.4.220`, OpenCV `4.13.0.92`, NumPy `2.2.6` ve Pillow `13.0.0` doğrulandı. [Resmi YOLO11 ağırlıkları](https://github.com/ultralytics/assets/releases/tag/v8.3.0)
- NVIDIA RTX 4060 Laptop GPU, 8188 MiB, sürücü 621.47. Sürücünün bildirdiği CUDA sürümü 13.5, PyTorch çalışma zamanı 12.8. `torch.cuda.is_available()` sonucu `True`. `cuda:0` üzerindeki küçük tensor işlemi `14` döndürdü. Demo `auto` ile `cuda:0` seçti ve modelin gerçek cihazı `cuda:0` olarak kaydedildi.

### Gerçek model ve performans

Ölçüm 512×512 insan görüntüsünde, giriş görüntüsü bellekte hazırken yapıldı. İlk inference ve bir ek ısınma karesinden sonra cihaz başına 10 kare ölçüldü. Motor kare süresi JPEG çözme, inference, bölge kararı ve işaretli JPEG kodlamasını içerir. Demo bekleme süresi ortalamaya dahil değildir. [NASA insan örneği](https://scikit-image.org/docs/stable/api/skimage.data.html#skimage.data.astronaut) · [CC0 kedi örneği](https://scikit-image.org/docs/stable/api/skimage.data.html#skimage.data.cat)

| Gerçek cihaz | Model yükleme | İlk inference / kare | Ek ısınma inference / kare | Ortalama inference / kare | Ölçülen kare süresine göre kapasite |
| --- | ---: | ---: | ---: | ---: | ---: |
| `cpu` | 196,21 ms | 1603,10 / 1609,46 ms | 52,81 / 59,64 ms | 48,46 / 54,34 ms | 18,40 kare/sn |
| `cuda:0` | 51,92 ms | 552,84 / 557,77 ms | 10,45 / 14,32 ms | 16,16 / 21,33 ms | 46,89 kare/sn |

İlk kare her iki cihazda 500 ms'yi aştı. Isınma sonrasında ölçülen ortalamalar 2 FPS için gereken 500 ms kare bütçesinin altında. 640×480 simülatör JPEG'iyle gerçek HTTP üzerinden GPU'da 5 kare ortalaması **33,74 ms** oldu.

- İnsan güveni CPU'da **0,8988**, GPU'da **0,8989**. Varsayılan bölgenin dışında kaldı. Kedi görüntüsünde GPU sonucu **0,8585** ve üç karede olay üretilmedi.
- Gerçek HTTP akışında geçerli JPEG, sıfır tespit ve sıfır olay doğrulandı. Bozuk JPEG `InvalidJPEG`, kamera arızası HTTP 503 kaynaklı `DeviceHTTPError` olarak raporlandı. Sıfırlamadan sonra görüntü alımı geri geldi. Simülatör kapanınca offline hatası doğrulandı. Uvicorn prosesleri kapandı ve iki portta dinleyici kalmadı.
- İşaretli örnekler `storage/ai-smoke/run-20261206-161637/` altında. `person-cpu.jpg`, `person-cuda-0.jpg`, `cat.jpg`, `simulator.jpg` ve normal demo komutundan `demo-auto.jpg` üretildi. Model ve test görüntüleri Git dışında.
- İlk canlı testte Ultralytics'in genel Pillow görüntü açma kancası, bozuk JPEG'i HEIF yükleme yoluna yönlendirdi. JPEG doğrulayıcı doğrudan Pillow JPEG çözücüsüne geçirildi ve otomatik ek paket kurulumu varsayılan olarak kapatıldı. Regresyon testi ve gerçek HTTP testi tekrar geçti.

### Kabul durumu

| Kriter | Sonuç |
| --- | --- |
| Otomatik testler | PASS · `pytest -v` ile 121 test, 19,64 sn, çıkış kodu 0. Aşama 0–1'in 56 testi dahil. |
| Paket ve Git doğrulaması | PASS · `pip check`, sabit sürüm eşleşmeleri, `git diff --check` ve kritik dışlama yolları. |
| Polygon, sınıf filtresi, ardışıklık ve cooldown | PASS · Kontrollü saat ve deterministik tespitler. |
| CPU/GPU gerçek inference, insan ve hayvan | PASS · İnsanda iki cihaz, kedide GPU. Köpek kararı deterministik testte doğrulandı. |
| Gerçek HTTP simülatör ve PC sağlık uç noktası | PASS · AI entegrasyonu gerçek Uvicorn üzerinden doğrulandı. Ayrı sağlık testi Torch, Ultralytics ve OpenCV import edilmeden HTTP 200 aldı. |
| Webcam ve fiziksel ESP32 | BLOCKED · Webcam açma, okuma, hata ve serbest bırakma mock testlerinde geçti. Fiziksel webcam ve ESP32 doğrulaması bekliyor. |
| GitHub ve Aşama 3 | BLOCKED · GitHub kullanıcı kararıyla ertelendi. Olay kaydı, arşiv, alarm, Telegram ve sağlıklı heartbeat entegrasyonu Aşama 3 onayı bekliyor. |

Aşama 2 teknik mimar tarafından onaylandı. SC-003 başlangıcında önceki 121 test yeniden geçti ve `pip check` bağımlılık sorunu bildirmedi.
