# ESP32-S3 pin ve donanım doğrulaması

Hedef ESP32-S3 N16R8 ve OV3660 olarak planlandı. Aşağıdaki maddeler için fiziksel kart ve üretici şeması doğrulaması bekleniyor.

| Kontrol | Durum |
| --- | --- |
| Kesin kart modeli ve PCB sürümü | BLOCKED · Kart etiketi ve üretici şeması doğrulanmadı. |
| Kamera GPIO haritası | BLOCKED · GPIO ataması yok. |
| OV3660 kamera bağlantıları | BLOCKED · Kamera ve bağlantı profili doğrulanmadı. |
| Kullanılabilir boş GPIO pinleri | BLOCKED · Kart şeması ve boş pinler doğrulanmadı. |
| PIR bağlantı pini | BLOCKED · Atama ve fiziksel giriş testi bekliyor. |
| Buzzer bağlantı pini | BLOCKED · Atama ve sürücü doğrulaması bekliyor. |
| Header lehim durumu | BLOCKED · Fiziksel inceleme bekliyor. |
| Besleme ve lojik uyumluluğu | BLOCKED · Besleme, PIR çıkış seviyesi ve buzzer sürücüsü doğrulanmadı. |
| Fiziksel kamera başlatma | BLOCKED · Kamera profili ve donanım testi bekliyor. |
| Gerçek ESP32 firmware build ve flash | BLOCKED · Kesin kart profili doğrulanmadı. |

Fiziksel PIR ısınma süresi de kart üzerinde ölçüm bekliyor. Çekirdeğin 10 saniyelik başlangıç değeri simülatör sözleşmesinden geliyor. Native C++ testleri yazılım zamanlamasını doğrular.
