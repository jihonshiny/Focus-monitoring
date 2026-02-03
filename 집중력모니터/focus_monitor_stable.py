import cv2
import RPi.GPIO as GPIO
import time
from datetime import datetime
import csv

PIR_PIN = 4
LED_PIN = 17

GPIO.setmode(GPIO.BCM)
GPIO.setup(PIR_PIN, GPIO.IN)
GPIO.setup(LED_PIN, GPIO.OUT)

face_finder = cv2.CascadeClassifier('haarcascade_frontalface_default.xml')
camera = cv2.VideoCapture(0)
camera.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
camera.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)

print("=" * 60)
print("🎯 안정화된 집중력 모니터")
print("=" * 60)
print()
print("센서 안정화 중... (30초)")
time.sleep(30)
print("✅ 준비 완료!")
print()

# CSV 파일
session_id = datetime.now().strftime("%Y%m%d_%H%M%S")
csv_file = f'focus_log_{session_id}.csv'

with open(csv_file, 'w', newline='') as f:
    writer = csv.writer(f)
    writer.writerow(['Timestamp', 'Face', 'Motion', 'Status', 'Focus_Rate'])

print(f"📁 데이터 저장: {csv_file}")
print()

frame_count = 0
focus_count = 0
distracted_count = 0
away_count = 0

# 움직임 기록 (20초로 늘림)
movement_history = []
HISTORY_SIZE = 20  # 10 → 20

save_interval = 5
last_save = time.time()

try:
    while True:
        ret, photo = camera.read()
        if not ret:
            continue
        
        frame_count += 1
        
        # 얼굴 인식
        gray = cv2.cvtColor(photo, cv2.COLOR_BGR2GRAY)
        faces = face_finder.detectMultiScale(gray, 1.3, 5)
        face_detected = len(faces) > 0
        
        # 움직임 감지
        motion_detected = GPIO.input(PIR_PIN)
        movement_history.append(motion_detected)
        if len(movement_history) > HISTORY_SIZE:
            movement_history.pop(0)
        motion_count = sum(movement_history)
        
        # 집중도 판단 (더 엄격하게)
        if not face_detected:
            status = "이탈"
            status_text = "🚨 자리 이탈!"
            color = (0, 0, 255)
            GPIO.output(LED_PIN, GPIO.HIGH)
            away_count += 1
            
        elif motion_count > 15:  # 20초 중 15번 이상 = 산만
            status = "산만"
            status_text = "⚠️  산만함"
            color = (0, 165, 255)
            GPIO.output(LED_PIN, GPIO.HIGH)
            distracted_count += 1
            
        else:
            status = "집중"
            status_text = "✅ 집중 중!"
            color = (0, 255, 0)
            GPIO.output(LED_PIN, GPIO.LOW)
            focus_count += 1
        
        # 화면 표시
        for (x, y, w, h) in faces:
            cv2.rectangle(photo, (x, y), (x+w, y+h), color, 2)
        
        focus_rate = (focus_count / frame_count) * 100
        
        cv2.putText(photo, status_text, (10, 30),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.8, color, 2)
        
        cv2.putText(photo, f'Motion: {motion_count}/{HISTORY_SIZE}', (10, 70),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
        
        cv2.putText(photo, f'Focus: {focus_rate:.1f}%', (10, 110),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
        
        cv2.imshow('Focus Monitor (Stable)', photo)
        
        # 데이터 저장
        if time.time() - last_save >= save_interval:
            with open(csv_file, 'a', newline='') as f:
                writer = csv.writer(f)
                writer.writerow([
                    datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    face_detected,
                    motion_count,
                    status,
                    f"{focus_rate:.1f}"
                ])
            print(f"💾 저장: {datetime.now().strftime('%H:%M:%S')} | {status} | {focus_rate:.1f}%")
            last_save = time.time()
        
        if cv2.waitKey(1) == ord('q'):
            break

except KeyboardInterrupt:
    print("\n프로그램 종료 중...")

finally:
    camera.release()
    cv2.destroyAllWindows()
    GPIO.output(LED_PIN, GPIO.LOW)
    GPIO.cleanup()
    
    print()
    print("=" * 60)
    print("📊 세션 통계")
    print("=" * 60)
    print(f"총 프레임: {frame_count}개")
    print(f"집중: {focus_count}회 ({focus_count/frame_count*100:.1f}%)")
    print(f"산만: {distracted_count}회 ({distracted_count/frame_count*100:.1f}%)")
    print(f"이탈: {away_count}회 ({away_count/frame_count*100:.1f}%)")
    print()
    print(f"📁 데이터 저장: {csv_file}")
    print("=" * 60)