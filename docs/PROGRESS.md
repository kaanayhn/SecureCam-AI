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

Aşama 1 için teknik mimarın onayı bekleniyor.
