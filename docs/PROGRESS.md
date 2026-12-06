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
