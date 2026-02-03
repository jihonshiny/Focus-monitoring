import cv2
import RPi.GPIO as GPIO
import time
from datetime import datetime

# GPIO 설정
PIR_PIN = 4   # PIR 센서
LED_PIN = 17  # 빨간 LED

GPIO.setmode(GPIO.BCM)
GPIO.setup(PIR_PIN, GPIO.IN)
GPIO.setup(LED_PIN, GPIO.OUT)

# 얼굴 인식 준비
face_finder = cv2.CascadeClassifier('haarcascade_frontalface_default.xml')

# 카메라 켜기
camera = cv2.VideoCapture(0)
camera.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
camera.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)

print("=" * 60)
print("🎯 통합 집중력 모니터 시스템")
print("=" * 60)
print()
print("센서 안정화 중... (30초)")
time.sleep(30)
print("✅ 준비 완료!")
print()
print("📌 집중도 판단 기준:")
print("   ✅ 집중: 얼굴 정면 + 움직임 적음")
print("   ⚠️  산만: 움직임 많음")
print("   🚨 이탈: 얼굴 없음")
print()
print("Press 'q' to quit")
print()

# 통계 변수
frame_count = 0
focus_count = 0
distracted_count = 0
away_count = 0

# 움직임 기록 (최근 10초)
movement_history = []
HISTORY_SIZE = 10

while True:
    ret, photo = camera.read()
    if not ret:
        continue
    
    frame_count += 1
    
    # 1. 얼굴 인식
    gray = cv2.cvtColor(photo, cv2.COLOR_BGR2GRAY)
    faces = face_finder.detectMultiScale(gray, 1.3, 5)
    
    face_detected = len(faces) > 0
    
    # 2. 움직임 감지
    motion_detected = GPIO.input(PIR_PIN)
    
    # 움직임 기록 업데이트
    movement_history.append(motion_detected)
    if len(movement_history) > HISTORY_SIZE:
        movement_history.pop(0)
    
    # 최근 10초 움직임 계산
    motion_count = sum(movement_history)
    
    # 3. 집중도 판단
    if not face_detected:
        # 얼굴 없음 = 자리 이탈
        status = "🚨 자리 이탈!"
        color = (0, 0, 255)  # 빨강
        GPIO.output(LED_PIN, GPIO.HIGH)  # LED 켜기
        away_count += 1
        
    elif motion_count > 7:
        # 움직임 많음 = 산만
        status = "⚠️  산만함 (움직임 과다)"
        color = (0, 165, 255)  # 주황
        GPIO.output(LED_PIN, GPIO.HIGH)  # LED 켜기
        distracted_count += 1
        
    else:
        # 얼굴 있음 + 움직임 적음 = 집중
        status = "✅ 집중 중!"
        color = (0, 255, 0)  # 초록
        GPIO.output(LED_PIN, GPIO.LOW)   # LED 끄기
        focus_count += 1
    
    # 4. 얼굴에 네모 그리기
    for (x, y, w, h) in faces:
        cv2.rectangle(photo, (x, y), (x+w, y+h), color, 2)
    
    # 5. 화면에 정보 표시
    cv2.putText(photo, status, (10, 30),
                cv2.FONT_HERSHEY_SIMPLEX, 0.8, color, 2)
    
    cv2.putText(photo, f'Motion: {motion_count}/10', (10, 70),
                cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
    
    cv2.putText(photo, f'Faces: {len(faces)}', (10, 100),
                cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
    
    # 통계
    if frame_count > 0:
        focus_rate = (focus_count / frame_count) * 100
        cv2.putText(photo, f'Focus: {focus_rate:.1f}%', (10, 450),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
    
    cv2.imshow('Focus Monitor', photo)
    
    # 종료
    if cv2.waitKey(1) == ord('q'):
        break

# 정리
camera.release()
cv2.destroyAllWindows()
GPIO.output(LED_PIN, GPIO.LOW)
GPIO.cleanup()

# 최종 통계
print()
print("=" * 60)
print("📊 세션 통계")
print("=" * 60)
print(f"총 프레임: {frame_count}개")
print(f"집중: {focus_count}회 ({focus_count/frame_count*100:.1f}%)")
print(f"산만: {distracted_count}회 ({distracted_count/frame_count*100:.1f}%)")
print(f"이탈: {away_count}회 ({away_count/frame_count*100:.1f}%)")
print("=" * 60)