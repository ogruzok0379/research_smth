#!/bin/bash
git clone https://github.com/ogruzok0379/research_smth
set -e

# Установка системных зависимостей
sudo apt update
sudo apt install -y python3 python3-pip python3-venv python3-full curl zstd

# Установка Ollama
curl -fsSL https://ollama.com/install.sh | sh

# Запуск Ollama в фоне
ollama serve > /dev/null 2>&1 &
sleep 3

# Скачивание модели qwen2.5:14b (может занять 5-15 минут)
ollama pull qwen2.5:14b

# Настройка Python-окружения
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt

# Для запуска: source .venv/bin/activate && python src/main.py

## Структура проекта
- `src/agent.py` — основной агент с циклом рассуждений
- `src/tools.py` — инструмент веб-поиска (WebSearchTool)
- `src/main.py` — CLI-интерфейс
- `tests/` — юнит-тесты с моками
- `skills/web_search.md` — описание навыка веб-поиска
- `SPEC.md` — спецификация требований
- `AGENTS.md` — инструкции для ИИ-агента (OpenCode)

Поиск в интернете для локальной модели(поув ущербный но работает)
