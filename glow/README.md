# Запуск в режиме симуляции
python main.py program.glow

# Запуск с подключением к реальному устройству
python main.py program.glow --device /dev/ttyUSB0

# Указание количества светодиодов (по умолчанию 8)
python main.py program.glow --device /dev/ttyUSB0 --device-leds 16

# Справка
python main.py --help
