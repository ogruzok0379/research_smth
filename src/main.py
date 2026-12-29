import importlib.util
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

_REQUIRED_MODULES = ("bs4", "requests")
_missing = [name for name in _REQUIRED_MODULES if importlib.util.find_spec(name) is None]
if _missing:
    _venv_python = ROOT / ".venv" / "bin" / "python"
    if (
        _venv_python.exists()
        and os.path.abspath(sys.executable) != str(_venv_python)
    ):
        os.execv(
            str(_venv_python),
            [str(_venv_python), str(Path(__file__).resolve()), *sys.argv[1:]],
        )
    raise SystemExit(
        "Не установлены зависимости: "
        f"{', '.join(_missing)}. "
        "Активируйте .venv и установите requirements.txt: "
        "source .venv/bin/activate && pip install -r requirements.txt"
    )

from src.agent import ResearchAgent


def main() -> None:
    print("=" * 60)
    print("🚀 Research Buddy — ваш персональный исследователь")
    print("=" * 60)
    print("Введите тему для изучения (или 'exit' для выхода)\n")
    
    agent = ResearchAgent()
    
    while True:
        try:
            user_input = input("\n👤 Вы: ").strip()
            
            if user_input.lower() in ['exit', 'quit', 'выход']:
                print("👋 До свидания!")
                break
            
            if not user_input:
                continue
            
            print("\n🤖 Агент думает...")
            response = agent.run(user_input)
            
            print("\n" + "=" * 60)
            print("🤖 Агент:")
            print("=" * 60)
            print(response)
            
            # Сохраняем результат
            agent.save_research(user_input, response)
            print("\n💾 Результат сохранен в research_notes/")
            
        except KeyboardInterrupt:
            print("\n\n👋 Прервано пользователем")
            break
        except Exception as e:
            print(f"\n❌ Ошибка: {e}")

if __name__ == "__main__":
    main()