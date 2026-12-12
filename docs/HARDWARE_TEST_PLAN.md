# SecureCam AI fiziksel donanım test planı

**Durum.** Kart, OV3660 ve yerel Wi-Fi üzerinden HTTP çekimi SC-006.3-F kapsamında onaylandı. PIR ve buzzer bağlantıları, bağımsız PCB doğrulaması ve elektriksel kısa devre ölçümü **BLOCKED**.

## Sipariş edilen parçalar

| Parça | Ürün kodu |
| --- | --- |
| ESP32-S3 N16R8 + OV3660 | KSTK-1351 |
| Arduino buzzer ses kartı | KSTK-6185 |
| HC-SR501 PIR | KSTK-10007 |
| MB102 830 pin breadboard | |
| Dişi-dişi jumper | |
| Erkek-dişi jumper | |
| 1000 µF 16 V elektrolitik kondansatör | |

## İlk güç verme ve bağlantı kuralları

- İlk güç vermede kartı tek USB veri kablosuyla ve ek sensör, buzzer veya kondansatör bağlamadan deneyin. USB ile harici beslemeyi kontrolsüz biçimde birleştirmeyin.
- Bağlantıları güç kapalıyken değiştirin. GPIO pinine 5 V uygulamayın. PIR çıkış seviyesini ve buzzer kartının giriş seviyesini ESP32'ye bağlamadan önce üretici belgesi ve ölçümle doğrulayın. Buzzer yükünün akımını GPIO üzerinden sürmeyin. [Espressif ESP32-S3 donanım tasarım rehberi](https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32s3/schematic-checklist.html)
- PIR ve buzzer için aday GPIO'lar [pin doğrulama kaydında](PINOUT.md) yer alır. Fiziksel bağlantı öncesinde başlık etiketi, hat eşlemesi ve bağlı devreler karta ait belge ve elektriksel kontrollerle doğrulanır.
- 1000 µF kondansatör ilk güç verme testinde gerekli değildir. Gerekirse yalnız doğrulanan besleme hattında, modül gereksinimine ve doğru polariteye göre değerlendirin.

## Uygulama sırası

| Adım | Kontrol | Kabul kanıtı |
| --- | --- | --- |
| 1 | Paket içeriğini ve fiziksel kartı inceleyin. | Kart, kamera, modüller ve gelen aksesuarların ürün kodları kaydedildi. Konnektör hasarı olmadığı görüldü. |
| 2 | Kart etiketini ve PCB sürümünü belirleyin. | Etiket ve PCB baskısı fotoğraflandı. Eşleşen üretici şeması kaydedildi. |
| 3 | Header lehim durumunu kontrol edin. | Header'ın ayrı veya lehimli olduğu, lehim ve kısa devre kontrolü kaydedildi. |
| 4 | Kartı USB veri kablosuyla bilgisayara bağlayın. | Yalnız USB bağlıyken Windows yeni aygıtı tanıdı. |
| 5 | Seri portu ve ESP32-S3 kimliğini doğrulayın. | COM portu ve ESP32-S3 yonga kimliği seri araçla okundu. Bu adımda flash yazılmadı. [Espressif esptool komutları](https://docs.espressif.com/projects/esptool/en/latest/esp32s3/esptool/basic-commands.html) |
| 6 | Flash ve PSRAM kapasitesini kontrol edin. | Flash kimliği ve boyutu okundu. PSRAM kapasitesi modül etiketi ve uygun tanılama ile doğrulandı. |
| 7 | Kesin PlatformIO kart profilini belirleyin. | Kart tanımı, flash/PSRAM yapılandırması ve USB özellikleri ölçüm ve şemayla eşleşti. |
| 8 | Kamera pin haritasını doğrulayın. | Aynı PCB sürümü için sensör, kamera bağlantı şeması ve PlatformIO tanımı karşılaştırıldı. |
| 9 | Yalnız kamera içeren ilk firmware'i derleyip test edin. | Doğrulanmış profille derleme ve yetkili flash kaydı ile sensör başlatma sonucu kaydedildi. |
| 10 | En az 20 ardışık JPEG çekin. | 20 çekimin tamamı açılıyor. Boyutlar kaydedildi, reset görülmedi ve tüm framebuffer'lar iade edildi. |
| 11 | Wi-Fi bağlantısını doğrulayın. | Güvenilir yerel ağda bağlantı kuruldu. Kesinti ve yeniden bağlanma süreleri ölçüldü, yerel döngü çalışmaya devam etti. |
| 12 | Kullanılabilir GPIO pinlerini belirleyin. | Üretici şeması ve kart ölçümü, ayrılmış işlevler dışında kullanılabilir pinleri doğruladı. |
| 13 | PIR besleme ve lojik seviyesini doğrulayın. | Modül beslemesi, çıkış seviyeleri ve lojik uyumluluğu kart bağlanmadan önce ölçüldü. |
| 14 | PIR'ı bağımsız test edin. | Fiziksel ısınma süresi, LOW/HIGH ve taze yükselen kenar gözlendi. Sürekli HIGH tekrar alarm üretmedi. |
| 15 | Buzzer beslemesini ve tetikleme polaritesini doğrulayın. | Ürün belgesi ile besleme, kontrol girişi ve aktif seviye ölçümü eşleşti. |
| 16 | Buzzer'ı bağımsız test edin. | Güç verildiğinde kapalı kaldı. Kontrollü tetikte çalıştı ve süre sonunda kapandı. |
| 17 | Birleşik firmware'i test edin. | Kamera, PIR ve buzzer birlikte çalıştı. Kamera meşgulken ve Wi-Fi kesikken alarm zaman aşımı, DISARM ve SILENCE doğrulandı. |
| 18 | Gerçek cihaz API entegrasyonunu test edin. | PC istemcisi beş uç noktayı, anahtar reddini, geçerli JPEG'i, hızlı DISARM–ARM sonrası `409 arm_session_mismatch` ve 15 sn heartbeat fallback'i doğruladı. |
| 19 | Telegram entegrasyonunu test edin. | İzinli hesapla komut ve bildirim doğrulandı. Yetkisiz hesap reddedildi. Ağ kesilince yerel alarm çalıştı. |
| 20 | Bilgisayar kapalıyken çalışmayı test edin. | Heartbeat zaman aşımıyla STANDALONE modu, yerel PIR ve buzzer, ham Telegram fotoğrafı ve internet kesintisinde yerel alarm doğrulandı. |
| 21 | Tam sistem kararlılığını test edin. | En az 30 dakikalık kayıtta reset, sızıntı ve kilitlenme görülmedi. Yeniden bağlantı, JPEG başarısı, alarm süreleri ve uçtan uca gecikme ölçüldü. |

Her adım için kart profili, firmware sürümü, ölçüm, beklenen ve gerçek sonuç kaydedilir. Başarısız elektriksel veya kart doğrulaması, ilgili sonraki fiziksel bağlantıya geçmeden çözülür. Gerçek anahtar, parola ve token test loglarına eklenmez.

API adımında yanlış anahtar, bozuk ve aşırı büyük JSON, kesilen JPEG istemcisi ve eşzamanlı alarm işlemi denenir. Telegram adımında sertifika zinciri, saat senkronizasyonu öncesi komut reddi, gelecekteki veya süresi geçmiş mesaj, NVS yazma hatası ve yeniden başlatma sonrası offset davranışı kaydedilir. Ağ ve fotoğraf aktarımı sürerken fiziksel buzzer kapanışı ayrıca ölçülür. Genel `s3_compile` hedefi bu fiziksel kontrollerin yerine geçmez.

## SC-006.4 PIR ve buzzer bağlantı taslağı

Fiziksel kablolamanın önkoşulları teknik mimar onayı, kartın kısa devre ve hat sürekliliği kontrolü, modül uç sıralarının doğrulanması ve karttan ayrı modül ölçümleridir. Bus ya da LED paylaşımı, GPIO üzerindeki gerilim ve besleme akım bütçesi her iki aday için belgelenir. ESP32 için tek USB besleme öngörülür. Ayrı modül beslemesi gerekirse lojik referans için GND ortak olur. Pozitif besleme hatlarının doğrudan birleştirilmesi USB'ye geri akım riski taşır. Kart üzerindeki `5V` pininin VBUS bağlantısı ve akım bütçesi bilinmediğinden besleme çıkışı olarak kullanımı bekler.

### HW-416-B PIR

| Modül ucu | Koşullu bağlantı | Doğrulama |
| --- | --- | --- |
| VCC | Doğrulanmış ve akım sınırlı 5 V besleme | Satıcı HC-SR501 için 5–12 V besleme ve 5 V nominal kullanım bildiriyor. Fiziksel modül etiketi ve akımı ölçülür. |
| GND | ESP32 ve besleme ile ortak GND | Modül üzerindeki pin sırası etiket ve süreklilik kontrolüyle belirlenir. |
| OUT | GPIO1 dijital giriş, seviye ve güç sıralaması doğrulandığında | Nominal HIGH 3,3 V. Modül karttan ayrı beslenirken boşta, hareket ve ilk açılış seviyeleri ölçülür. ESP32'nin enerjisiz kaldığı durumda OUT üzerinden geri besleme olmaması doğrulanır. |

ESP32-S3 için 3,3 V beslemede `VIH` en az yaklaşık 2,48 V, `VIL` en fazla yaklaşık 0,83 V. Nominal 3,3 V PIR çıkışı bu eşiklerle uyumludur. Fiziksel OUT gerilimi ve geçişleri ölçülmeyi bekliyor. Uygun sınırların dışında kalan çıkış veya bağımsız besleme sıralamasında geri besleme riski için, GPIO'ya bağlamadan önce uygun seviye uyarlaması gerekir. Fiziksel ısınma ölçümü için 30–60 saniye referans alınır ve kararlı LOW gözlenir. Yazılımın 10 saniyelik PIR ısınma değeri korunur. [HC-SR501 satıcı verileri](https://www.komponentci.net/hc-sr501-pir-sensor-hareket-algilama-sensoru-pmu350) · [Espressif ESP32-S3 elektriksel özellikleri](https://documentation.espressif.com/esp32_s3_datasheet_en.pdf) · [Adafruit PIR stabilizasyon testi](https://learn.adafruit.com/pir-passive-infrared-proximity-motion-sensor/testing-a-pir)

### LOW etiketli GND/I/O/VCC buzzer

Satıcı 3,3–5 V besleme bildiriyor. Sayfadaki tetik açıklaması modülün LOW etiketini, I/O iç bağlantısını ve giriş akımını doğrulamaya yetmiyor. Karttan ayrı testte aktif seviye, boşta I/O gerilimi, giriş akımı, yük akımı ve açılış davranışı ölçülür. [KSTK-6185 satıcı verileri](https://www.komponentci.net/arduino-buzzer-ses-karti-pmu6340)

| Modül ucu | 3,3 V dalı, ölçüm uygunsa | 5 V gerekiyorsa veya I/O 5 V'a çekiliyorsa |
| --- | --- | --- |
| VCC | Uygun akım kapasitesine sahip, GPIO ile uyumlu açılış/kapanış sağlayan doğrulanmış 3,3 V hat | Akım sınırlı, doğrulanmış 5 V modül beslemesi |
| GND | Ortak GND | Ortak GND, MOSFET source ile aynı referans |
| I/O | GPIO14. LOW etkin, HIGH kapalı olduğu ölçülür. Reset sırasında girişin kapalı kalması için 3,3 V'a harici pull-up. | GPIO14 yalnız 3,3 V ile sürülebilen N-MOSFET'in gate ucunu kontrol eder. Drain modül I/O'ya, source GND'ye gider. Gate pull-down reset sırasında transistörü kapatır. I/O, modül tarafında kendi beslemesine çekilerek kapalı tutulur. |

3,3 V dalında pull-up için 10 kΩ başlangıç adayıdır. Değer, ölçülen giriş devresi ve kapalı durum eşiğine göre seçilir. Gelecekteki fiziksel sürücü, çıkış yönünü seçmeden önce pasif seviyeyi hazırlar. 5 V dalında MOSFET'in 2,5–3,3 V gate gerilimindeki iletimi ve giriş akımını karşılaması doğrulanır. GPIO14 HIGH modül I/O'yu LOW'a çeker. GPIO14 LOW veya yüksek empedanstayken buzzer kapalı kalır. 5 V'a çekilen I/O'nun ESP32 pad'ine doğrudan bağlanması, ESP32 açık drenç modunda olsa bile pad'i 5 V'a maruz bırakır. Modül yük akımı beslemeden gelir. Her iki dalda da `BuzzerOutput::set_active(bool)` sözleşmesi korunur. Sürücü bileşenleri ve ölçümler bekliyor. [Espressif ESP32-S3 elektriksel özellikleri](https://documentation.espressif.com/esp32_s3_datasheet_en.pdf)

### Kondansatör ve MB102

| Parça | Plan |
| --- | --- |
| 1000 µF / 16 V elektrolitik | İlk testte kullanılmaz. Ölçülen gerilim düşüşü gerektirirse akım sınırlı veya kontrollü kalkışlı ayrı 5 V modül hattında, buzzer VCC/GND yakınına paralel değerlendirilir. `+` ucu doğrulanmış 5 V'a, gövdede eksi çizgisiyle belirtilen `−` ucu GND'ye gelir. USB VBUS'a doğrudan eklenmesi ilk akım darbesi yaratır. |
| MB102 830 pin breadboard | ESP32 kartı ve kamera FPC'si yalıtkan bir destek üzerinde kalır. Kart genişliği ve başlık açıklığı ölçülünceye kadar breadboard'a oturtma planlanmaz. Modül ve sürücü devresi MB102 üzerinde konumlanır. ESP32 erkek başlığında jumper'ın dişi ucu, breadboard'da erkek ucu kullanılır. Dişi-dişi jumper, iki ucu da erkek başlıklı modüllere uygundur. 2,54 mm delik aralığı, güç rayı bölmeleri ve aynı sıradaki bağlı delikler süreklilikle kontrol edilir. |

[TI USB ilk akım ve VBUS kapasitesi](https://www.ti.com/lit/ds/symlink/tpd1s414.pdf#page=14) · [830 noktalı breadboard bağlantı çizimi](https://makerselectronics.com/wp-content/uploads/2025/04/ZY-201-Solderless-Breadboard-830-Points.pdf#page=2)

### Onay sonrası fiziksel test sırası

| Adım | Kabul kanıtı |
| --- | --- |
| 0. Elektriksel ön kontrol | Güç kapalıyken lehim köprüsü, besleme hatları ve aday pinler kontrol edilir. ESP32'den ayrı koşullarda PIR'ın seviyeleri, buzzer'ın boşta I/O seviyesi, polaritesi ve akımı kaydedilir. Kontrol tamamlanmadan bağlantılı teste geçilmez. |
| 1. Yalnız PIR | Fiziksel ısınma ve boşta LOW kaydedilir. Hareketle yükselen kenar, darbe uzunluğu ve LOW'a dönüş ölçülür. Sürekli HIGH ve ARM anında zaten HIGH olan hattın yeni yükselen kenar üretmediği doğrulanır. |
| 2. Yalnız buzzer | Güç veriş, RESET ve firmware başlatma boyunca kapalı kalır. Kontrollü alarm etkinleşir ve 5.000 ms sonunda kendiliğinden kapanır. `DISARM` ve `SILENCE` erken kapanışı ayrıca ölçülür. |
| 3. PIR ve buzzer | `DISARM` iken hareketle alarm çıkmaz. `ARM + STANDALONE` durumunda yeni yükselen kenar yerel alarm üretir ve 30 sn PIR cooldown korunur. `AI_ACTIVE` iken PIR yerel alarm başlatmaz. Heartbeat 15 sn zaman aşımında STANDALONE'a geçiş gözlenir. `SILENCE` alarmı keser, ARM korunur. `DISARM` hem alarmı keser hem ARM durumunu kapatır. |
| 4. Kamera ve Wi-Fi ile eşzamanlı | 20 ardışık kareyi ve 60 saniyelik 2 FPS denemesini SC-006.3-F ile karşılaştır. JPEG/CRC ve tampon iadesiyle birlikte gecikme, besleme düşümü, bellek ve reset nedenlerini kaydet. Çekim ve Wi-Fi kesintisi sırasında fiziksel alarmın zamanında kapanması ile yerel `DISARM` davranışını doğrula. |

Isınma, besleme düşümü, reset, brownout, watchdog veya beklenmeyen tetiklemede ilgili test durur. Her fiziksel adım **BLOCKED**.
