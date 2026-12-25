
# reliable program

## Добавлено
- собирает валидные измерения
- битые пакеты отсеивает, отсеивает невалид значения

пакеты temperature ≈ 999.99, pressure ≈ -500, которые проходят checksum и раньше попадали в CSV, теперь отсеиваются.
Плюс битые пакеты по checksum (sum(packet[:-1]) % 256 != packet[-1]) просто пропускаются — received растёт, valid/saved нет.

## Запуск
```bash
cd reliable_program
python main.py --duration 60 --connections 4
```
