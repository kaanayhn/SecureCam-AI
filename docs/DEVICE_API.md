# ESP32 cihaz API sözleşmesi

Firmware HTTP adaptörü için referans, güncel Python simülatörü ve `app/camera/contracts.py` dosyasıdır. PC tarafındaki `Esp32Client` bu sözleşmeyi kullanır. SC-005.1 çekirdeği durum ve komut kararlarını sağlar. SC-005.2 `DeviceApi`, beş uç noktanın transporttan bağımsız işleyicisini, anahtar denetimini, hata eşlemesini ve JSON yanıtlarını sağlar.

## Uç noktalar

Beş uç noktanın tamamı `X-Device-Key` başlığı ister. Simülatörde eksik veya hatalı anahtar `401` ve `{"error":"Missing or invalid device key"}` döndürür. PC istemcisi `401` ve `403` yanıtlarını kimlik doğrulama hatası olarak işler. Yerel HTTP, anahtarı ağ üzerinde şifrelemez. Erişim güvenilir yerel ağla sınırlıdır.

Firmware işleyicisi de eksik, yanlış ve boş yapılandırılmış anahtarı `401` ile reddeder. Karşılaştırma yapılandırılmış anahtarın tüm baytlarını, eşleşen öneke bağlı erken çıkış olmadan işler. Anahtar ve istemciden gelen metinler hata yanıtlarına yazılmaz.

| Yöntem ve yol | Başarı yanıtı |
| --- | --- |
| `GET /health` | `200` ve `ok`, `camera_ok`, `uptime_ms` alanlarını içeren JSON. |
| `GET /status` | `200` ve aşağıdaki cihaz durumunun tamamı. |
| `GET /snapshot` | `200`, `Content-Type: image/jpeg` ve `Cache-Control: no-store` ile tek kare. Kamera kullanılamadığında, meşgul olduğunda veya sürücü kullanılabilir JPEG tamponu döndürmediğinde `503`, JSON `error` ve `Cache-Control: no-store`. |
| `POST /heartbeat` | Gövde gerekmez. `200` ve `{"ok":true}`. Geçerli istek zaman aşımını yeniler ve `AI_ACTIVE` modunu açar. PC yalnız sağlıklı ve güncel AI karelerinden sonra heartbeat gönderir. |
| `POST /control` | JSON komut. `200` yanıtında komut sonrası güncel cihaz durumu döner. |

Örnek cihaz durumu:

```json
{
  "mode": "STANDALONE",
  "armed": false,
  "alarm_active": false,
  "camera_ok": false,
  "pir_state": false,
  "uptime_ms": 0,
  "arm_session_id": null
}
```

`mode` yalnız `STANDALONE` veya `AI_ACTIVE` olabilir. `armed`, `alarm_active`, `camera_ok` ve `pir_state` JSON boolean değerleridir. `uptime_ms` negatif olmayan tam sayıdır. `arm_session_id` alanı her yanıtta vardır. Cihaz kuruluysa UUID, devre dışıysa `null` döner. Kamera sağlığı firmware çekirdeğinde `false` başlar ve sürücü tarafından güncellenir. Simülatörün varsayılan fixture kamerası açılışta sağlıklı raporlanır.

## Kontrol komutları

`action` alanı `ARM`, `DISARM`, `SILENCE` veya `TRIGGER_ALARM` olmalıdır. PC istemcisi kullanılmayan `event_id` ve `arm_session_id` alanlarını `null` olarak gönderebilir. Bilinmeyen JSON alanları ve hatalı değerler `422` ile reddedilir. `TRIGGER_ALARM` için iki alan da zorunludur.

```json
{
  "action": "TRIGGER_ALARM",
  "event_id": "829d1b28-2587-402e-8e3b-3aca27c40ee1",
  "arm_session_id": "5028c7da-39a0-42ae-b16c-3cdb28dfa90b"
}
```

- `event_id`, baş ve sondaki Unicode boşluklar çıkarıldıktan sonra 1–128 Unicode karakter içeren JSON dizgesidir. PC olay servisi UUID dizgesi kullanır. Adaptör geçerli UTF-8 dizgesinin uzunluğunu korumalıdır.
- `arm_session_id`, `GET /status` veya `ARM` yanıtından alınan güncel UUID’dir. İlk ARM yeni bir oturum oluşturur. Tekrarlı ARM, SILENCE ve mod değişimleri oturumu korur. DISARM oturumu iptal eder ve alarmı kapatır.
- Yeni bir olay yalnız cihaz kurulu ve `AI_ACTIVE` ise kabul edilir. Güncel oturumla aynı olay tekrarlandığında güncel durumla `200` döner. Tekrar alarmı başlatmaz, uzatmaz ve heartbeat zaman aşımından sonra da bu şekilde yanıtlanır. Farklı bir olay alarm sürerken kabul edilirse kimliği hatırlanır ve mevcut alarmın bitişi korunur.
- Eski, geçersiz kılınmış veya eşleşmeyen oturumla gönderilen alarm `409` ve `{"error":"…","code":"arm_session_mismatch"}` döndürür. Yeni oturumla yeniden gönderilen ve geçmişte önceki oturuma ait olduğu görülen olay da aynı kodu döndürür. `AI_ACTIVE` dışında yeni olay için `409`, `error` alanıyla döner.

| Çekirdek sonucu | HTTP adaptörünün yanıtı |
| --- | --- |
| `Applied`, `Duplicate` | `200`, güncel cihaz durumu |
| `InvalidAction`, `InvalidEventId`, `MissingArmSession` | `422`, JSON `error`. UUID ayrıştırma hatası da bu aşamada reddedilir. |
| `ArmSessionMismatch` | `409`, JSON `error` ve `code: arm_session_mismatch` |
| `AlarmUnavailable` | `409`, JSON `error` |
| `SessionUnavailable` | `503`, JSON `error`. UUID üretimi başarısızsa çekirdek ARM uygulamaz. |

## HTTP adaptörü için sınır

Gelecekteki HTTP sunucusu yöntem, yol, başlıklar, istek boyutu ve JSON ayrıştırmasını yönetir. `POST /control` gövdesi bir JSON nesnesi olmalı. `action` zorunlu string, `event_id` ve `arm_session_id` isteğe bağlı string veya `null`. Ayrıştırıcı bilinmeyen alanı, yanlış tipi ve bozuk JSON'u reddedip işleyiciye geçersiz gövde olarak iletir. `DeviceApi` bu durumda da önce anahtarı kontrol eder. Kullanılabilir alanları iletmek için `ControlPayload` kullanılır. C++ işleyicisi UUID ve olay kimliği kurallarını uygular.

`ApiResponse` durum kodunu, içerik türünü, `no-store` bilgisini ve JSON gövdesini veya JPEG tamponunu taşır. HTTP adaptörü JPEG lease'ini gönderim tamamlanana ya da kesilene kadar saklar. Tampon otomatik olarak kamera kaynağına iade edilir. Kısmi veya geçersiz tampon sürücüye iade edilir ve `503` döner. İşleyici JPEG işaretlerini kontrol eder. PC istemcisi JPEG'i ayrıca çözümler.

Native test, üretilen yanıtları mevcut Pydantic `DeviceHealth`, `DeviceStatus` ve `HeartbeatAck` sınıflarıyla doğrular. Hata gövdeleri ve JPEG ayrı kontrol edilir. Gerçek HTTP sunucusu, gelen JSON'un cihazda ayrıştırılması ve fiziksel ağ aktarımı donanım entegrasyonunda doğrulanacak.

## Rehberden sonraki sözleşme değişiklikleri

Orijinal teknik rehberin öneri bölümünden sonra SC-003-FIX ile `arm_session_id` durum alanına ve alarm isteğine eklendi. `TRIGGER_ALARM` için `event_id` artık zorunlu. Eski oturumlar ve yakın geçmişte başka oturuma ait görülen olaylar `arm_session_mismatch` ile reddediliyor. Güncel JSON alanları ve hata kodları bu belgede yer alıyor.

Simülatör FIFO geçmişi 1.024 kayıt tutar. Firmware çekirdeği aynı kuralla 32 kayıt tutar. Kapasite dolunca en eski eklenen kayıt çıkar ve tekrar sorgusu sırasını yenilemez. Çıkarılmış kayıtlar veya yeniden başlatma öncesindeki kayıtlar için kalıcı tekrar koruması yoktur. Eski oturumun UUID’si, kayıt geçmişten düşse bile güncel oturumla eşleşmediği için reddedilir. `/sim/state` ve `/sim/reset` yalnız simülatör test uç noktalarıdır.
