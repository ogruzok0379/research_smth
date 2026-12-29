
import sys
sys.path.insert(0, '.')

from src.agent import ResearchAgent

def main():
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