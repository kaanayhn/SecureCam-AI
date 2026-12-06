# SecureCam AI

ESP32-S3 ve yapay zekâ destekli güvenlik kamerası prototipi. Aşama 0, Python servis iskeletini ve `GET /api/health` uç noktasını içerir. Bu aşamayı çalıştırmak için kamera, model veya API anahtarı gerekmez.

- [Teknik geliştirme rehberi](docs/SecureCam_AI_Gelistirme_Plani.md)
- [İlerleme ve test sonuçları](docs/PROGRESS.md)

## Windows kurulumu

VS Code'da proje klasörünü açın ve aşağıdaki komutları kök dizindeki PowerShell terminalinde çalıştırın. Tercih edilen sürüm Python 3.11'dir.

```powershell
py -3.11 -m venv .venv
```

`py` Python 3.11'i bulamazsa, kurulu yorumlayıcıyı tam yoluyla çağırın. Aşağıdaki yol kullanıcıya özel standart Windows kurulumuna aittir.

```powershell
& "$env:LOCALAPPDATA\Programs\Python\Python311\python.exe" -m venv .venv
```

Paketleri proje sanal ortamına yükleyin. Aşağıdaki komutlar ortamı etkinleştirmeden çalışır.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

VS Code, yorumlayıcı seçimi istediğinde `.venv\Scripts\python.exe` dosyasını seçin. İleride yerel yapılandırma gerektiğinde `.env.example` dosyasını `.env` olarak kopyalayabilirsiniz. Sağlık uç noktası için bu adım gerekmez.

## Servisi çalıştırma

`netstat -ano` ile yerel 8000 ve 8001 portlarını kontrol edin. Servis 8000 portunu kullanır. 8001 portu simülatör için ayrılmıştır.

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

İkinci bir PowerShell terminalinden isteği gönderin. Beklenen yanıt HTTP 200 ve `{"status":"ok","service":"securecam-ai"}` gövdesidir. İlk terminalde `Ctrl+C` ile servisi durdurabilirsiniz.

```powershell
Invoke-WebRequest -Uri http://127.0.0.1:8000/api/health -UseBasicParsing |
    Select-Object StatusCode, Content
```

## Testler

```powershell
.\.venv\Scripts\python.exe -m pytest -v
```
