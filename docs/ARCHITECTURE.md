# Mimari

```
timetable/
  domain/    veri modeli, kural kataloğu, toplu içe aktarma, elle taşıma, dışa aktarma
  solver/    CP-SAT motoru (arayüzden bağımsız)
  storage/   .timetable.json proje dosyaları
  i18n/      arayüz sözlükleri
  ui/        PySide6 arayüzü; çözücü ayrı bir iş parçacığında çalışır
```

`domain` ve `solver` Qt'ye bağlı değildir (çeviri katmanı dil tercihini saklamak
için `QtCore` kullanır).

## Çözücü

Her (ders, gün, saat, oda grubu) için bir ikili değişken kurulur.

- **Oda grubu:** aynı türde olan ve `room_required` kurallarında aynı şekilde
  geçen odalar birbirinin yerine geçebilir. Model yalnız gruptaki oda sayısını
  sınırlar; oda ataması çözümden sonra yapılır. Bloklar aralık olduğu için
  başlangıca göre açgözlü dağıtım her zaman yeterli oda bulur.
- **Bloklar:** aynı uzunluktakiler tek bir sayım kısıtıyla yerleştirilir; iki
  blok bitişemez.
- **Amaç:** sırasıyla yerleşmeyen saat (yalnız kısmi program turunda), tercih
  ihlali, derslerin erken saatlere çekilmesi.
- **İki tur:** önce her dersin tamamı zorunludur. Model çözümsüzse ya da
  sığmayacağı baştan belliyse, eksik saate izin veren ikinci bir tur çalışır.
- **Durma:** süre sınırı, `stop()` çağrısı ya da bir süre kayda değer iyileşme olmaması.

## Arayüzde dikkat

İşçi nesnesi (`SolverWorker`) iş parçacığı bittikten sonra arayüz tarafında
bırakılır. Arka planda `deleteLater` ile silmek PySide'da arayüzü kilitleyebiliyor.
