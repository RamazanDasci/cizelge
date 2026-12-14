# Timetable

[English](README.en.md)

Okullar için **ücretsiz, açık kaynak ders programı oluşturucu**. İnternet, hesap
ya da sunucu gerektirmez: verileriniz bilgisayarınızda kalır ve program orada
hesaplanır. Sıradan bir bilgisayarda çalışacak şekilde tasarlanmıştır.

![Örnek okulun üretilen ders programı](docs/ekran.png)

## Neler yapar?

- Öğretmen, şube, oda, ders saati ve dersleri elle ya da Excel'den yapıştırarak girin
- Blok dersler (`2+2+1`) ve özel odalar (laboratuvar, spor salonu…)
- Zorunlu ya da "tercih" olarak uygulanan kurallar: kapalı saatler, günlük ders
  sınırı, peş peşe ders, boş ders (pencere), gün sayısı, derslerin sırası ve daha fazlası
- Her şey sığmıyorsa sığanı yerleştirir, sığmayanı nedeniyle birlikte listeler
- Üretilen programda dersleri tıklayarak taşıyın
- Şube ve öğretmen programlarını yazdırılabilir HTML ya da CSV olarak dışa aktarın
- 11 arayüz dili

## Kurulum

Python 3.11 – 3.14 gerekir. Komutlar Windows PowerShell içindir.

```powershell
git clone https://github.com/RamazanDasci/timetable.git
cd timetable
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m timetable
```

İlk açılışta **Örnek Projeyi Dene** düğmesiyle hazır bir okul üzerinde gezebilirsiniz.

### Tek klasörlük .exe üretmek

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\scripts\build.ps1
```

Çıktı `dist\Timetable\` klasörüdür (yaklaşık 190 MB); Python kurulu olmayan
bilgisayara klasörü kopyalamak yeterlidir.

## Zayıf bilgisayarda kullanım

- Sonuç sayfasında **Performans → Hafif (az bellek)** daha az işlemci çekirdeği
  ve bellek kullanır.
- **Süre sınırı** kadar aranır; iyileşme durursa daha erken biter. **Durdur**
  düğmesi o ana kadarki en iyi programı verir.

Fikir vermesi için: 16 şube, haftada 496 ders saatlik yapay bir okulda, 4 işçiyle
tüm dersler yaklaşık 5 saniyede yerleşti; en yüksek bellek kullanımı 400–470 MB oldu.
Gerçek süre okulunuzun kurallarına ve bilgisayarınıza göre değişir.

## Bilinen eksikler

Katkıya en açık yerler:

- Kural adları, kural penceresi ve çözücü mesajları yalnız Türkçe
- Programda elle ders taşırken yalnız çakışmalar ve kapalı saat kuralları denetlenir
- Yalnız Windows'ta denendi

## Katkı ve lisans

[CONTRIBUTING.md](CONTRIBUTING.md) dosyasına bakın. Kod [MIT lisanslıdır](LICENSE).
Kullanılan kütüphaneler kendi lisanslarına tabidir:
[OR-Tools](https://github.com/google/or-tools) (Apache 2.0),
[Qt for Python / PySide6](https://doc.qt.io/qtforpython-6/) (LGPLv3).
