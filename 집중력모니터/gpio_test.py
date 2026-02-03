import RPi.GPIO as GPIO
import time

PIR_PIN = 4

GPIO.setmode(GPIO.BCM)
GPIO.setup(PIR_PIN, GPIO.IN)

print("GPIO 직접 테스트")
print("60초 대기...")
time.sleep(60)
print("테스트 시작!")
print()

for i in range(20):
    value = GPIO.input(PIR_PIN)
    print(f"{i+1}. GPIO 값: {value} ({'HIGH' if value else 'LOW'})")
    time.sleep(1)

GPIO.cleanup()