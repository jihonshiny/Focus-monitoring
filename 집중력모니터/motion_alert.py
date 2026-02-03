import RPi.GPIO as GPIO
import time

# 핀 설정
PIR_PIN = 4   # GPIO4 (움직임 센서)
LED_PIN = 17  # GPIO17 (빨간 LED)

# GPIO 설정
GPIO.setmode(GPIO.BCM)
GPIO.setup(PIR_PIN, GPIO.IN)
GPIO.setup(LED_PIN, GPIO.OUT)

print("=" * 60)
print("🎯 움직임 감지 + LED 경고 시스템")
print("=" * 60)
print()
print("센서 안정화 중... (30초)")
time.sleep(30)

print("✅ 시작!")
print()
print("📌 작동 방식:")
print("   - 움직임 감지 → 빨간 LED 켜짐!")
print("   - 움직임 없음 → LED 꺼짐")
print()
print("Ctrl+C로 종료")
print()

motion_count = 0
no_motion_count = 0

try:
    while True:
        if GPIO.input(PIR_PIN):
            # 움직임 감지!
            motion_count += 1
            GPIO.output(LED_PIN, GPIO.HIGH)  # LED 켜기
            print(f"👋 움직임 감지! 🔴 LED ON  (#{motion_count})")
            time.sleep(1)
        else:
            # 움직임 없음
            no_motion_count += 1
            GPIO.output(LED_PIN, GPIO.LOW)   # LED 끄기
            print(f"😴 움직임 없음 ⚫ LED OFF (#{no_motion_count})")
            time.sleep(1)

except KeyboardInterrupt:
    print()
    print("=" * 60)
    print(f"통계:")
    print(f"  움직임 감지: {motion_count}번")
    print(f"  움직임 없음: {no_motion_count}번")
    print("=" * 60)
    GPIO.output(LED_PIN, GPIO.LOW)
    GPIO.cleanup()
    print("종료")