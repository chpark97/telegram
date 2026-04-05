"""Crystal Miner - 텔레그램 미니앱 게임 실행 스크립트

사용법:
  1. .env 파일 또는 환경변수에 BOT_TOKEN 설정
  2. python main.py 실행 (서버 + 봇 동시 실행)

환경변수:
  BOT_TOKEN   - 텔레그램 봇 토큰 (@BotFather에서 발급)
  WEBAPP_URL  - 미니앱 HTTPS URL (예: https://yourdomain.com)
  SERVER_URL  - 백엔드 서버 URL (기본: http://localhost:8000)
"""
import subprocess
import sys
import os


def main():
    print("⛏️  Crystal Miner 시작!")
    print("=" * 40)

    if not os.getenv("BOT_TOKEN"):
        print("⚠️  BOT_TOKEN 환경변수를 설정해주세요!")
        print("   export BOT_TOKEN='your-bot-token-here'")
        print("   export WEBAPP_URL='https://your-domain.com'")
        sys.exit(1)

    # Start server in background
    print("🌐 서버 시작중... (port 8000)")
    server = subprocess.Popen([sys.executable, "server.py"])

    # Start bot
    print("🤖 봇 시작중...")
    try:
        subprocess.run([sys.executable, "bot.py"])
    except KeyboardInterrupt:
        print("\n👋 종료합니다!")
    finally:
        server.terminate()


if __name__ == "__main__":
    main()
