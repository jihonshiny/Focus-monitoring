import RPi.GPIO as GPIO
import time

# 핀 설정
PIR_PIN = 7  # GPIO4 (7번 핀)

# GPIO 모드 설정
GPIO.setmode(GPIO.BCM)
GPIO.setup(PIR_PIN, GPIO.IN)

print("=" * 60)
print("PIR 센서 테스트")
print("=" * 60)
print()
print("센서가 안정화되는 중... (30초 대기)")
print("센서에 하얀 돔이 있으면 정상입니다")
print()

# 센서 안정화 (중요!)
time.sleep(30)

print("✅ 준비 완료!")
print()
print("📌 손을 흔들어보세요!")
print("   - 움직임 감지되면: '👋 움직임 감지!'")
print("   - 움직임 없으면: '😴 움직임 없음'")
print()
print("Ctrl+C로 종료")
print()

try:
    while True:
        if GPIO.input(PIR_PIN):
            print("👋 움직임 감지! (" + time.strftime("%H:%M:%S") + ")")
            time.sleep(1)
        else:
            print("😴 움직임 없음 (" + time.strftime("%H:%M:%S") + ")")
            time.sleep(1)

except KeyboardInterrupt:
    print()
    print("프로그램 종료")
    GPIO.cleanup()