# Katkı rehberi

Hata bildirimi, çeviri, belge ve kod katkıları memnuniyetle karşılanır.
You are welcome to write issues and pull requests in English.

## Geliştirme

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m unittest discover -s tests
```

Testler ekran gerektirmez (`QT_QPA_PLATFORM=offscreen` kendiliğinden ayarlanır).

## Ne nerede?

[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) dosyasına bakın.

## Yeni kural eklemek

1. `timetable/domain/rules.py` içine `RuleDefinition` ekleyin.
2. `timetable/solver/engine.py` → `_ModelBuilder._add_rule` içinde uygulayın; zorunlu
   ve tercih davranışı için `at_most`, `at_least`, `equal`, `forbid` yardımcıları var.
3. `tests/test_solver_rules.py` içine davranışını sınayan bir test yazın.

## Yeni dil eklemek

`timetable/i18n/locales/en.json` dosyasını kopyalayıp çevirin ve dil kodunu
`timetable/i18n/catalog.py` dosyasına ekleyin. Testler tüm sözlüklerde aynı
anahtarların bulunmasını ister.

## İlkeler

- Uygulama ağ bağlantısı, hesap ya da telemetri gerektirmez.
- Düşük donanım önemlidir: çözücüyü değiştiriyorsanız büyük bir okulda süreyi ve
  belleği de ölçün.
- Gerçek öğrenci ya da personel verisini depoya ya da hata bildirimine eklemeyin.
