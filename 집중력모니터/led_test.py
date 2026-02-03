import RPi.GPIO as GPIO
import time

# 핀 설정
LED_PIN = 17  # GPIO17 (11번 핀)

# GPIO 설정
GPIO.setmode(GPIO.BCM)
GPIO.setup(LED_PIN, GPIO.OUT)

print("=" * 60)
print("빨간 LED 테스트")
print("=" * 60)
print()
print("LED가 깜빡입니다!")
print("Ctrl+C로 종료")
print()

try:
    count = 0
    while True:
        count += 1
        
        # LED 켜기
        GPIO.output(LED_PIN, GPIO.HIGH)
        print(f"🔴 LED ON  (#{count})")
        time.sleep(1)
        
        # LED 끄기
        GPIO.output(LED_PIN, GPIO.LOW)
        print(f"⚫ LED OFF (#{count})")
        time.sleep(1)

except KeyboardInterrupt:
    print()
    print("LED 끄기...")
    GPIO.output(LED_PIN, GPIO.LOW)
    GPIO.cleanup()
    print("종료")