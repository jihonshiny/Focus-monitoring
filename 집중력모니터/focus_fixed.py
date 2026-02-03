import cv2
import RPi.GPIO as GPIO
import time
from datetime import datetime
import csv
import os

LED_PIN = 17
GPIO.setmode(GPIO.BCM)
GPIO.setup(LED_PIN, GPIO.OUT)

print("=" * 70)
print("🎯 집중력 모니터 (고감도 얼굴 인식)")
print("=" * 70)
print()

# cascade 파일 경로 찾기
cascade_paths = [
    'haarcascade_frontalface_default.xml',
    '/usr/share/opencv4/haarcascades/haarcascade_frontalface_default.xml',
    '/usr/local/share/opencv4/haarcascades/haarcascade_frontalface_default.xml'
]

face_cascade = None
for path in cascade_paths:
    if os.path.exists(path):
        face_cascade = cv2.CascadeClassifier(path)
        if not face_cascade.empty():
            print(f"✅ Cascade 로드 성공: {path}")
            break

if face_cascade is None or face_cascade.empty():
    print("❌ Cascade 파일을 찾을 수 없습니다!")
    print("다음 명령어 실행:")
    print("wget https://raw.githubusercontent.com/opencv/opencv/master/data/haarcascades/haarcascade_frontalface_default.xml")
    exit()

camera = cv2.VideoCapture(0)
camera.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
camera.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)

if not camera.isOpened():
    print("❌ 카메라를 열 수 없습니다!")
    exit()

print("✅ 카메라 준비 완료!")
print()

session_id = datetime.now().strftime("%Y%m%d_%H%M%S")
csv_file = f'focus_log_{session_id}.csv'

with open(csv_file, 'w', newline='') as f:
    writer = csv.writer(f)
    writer.writerow(['Timestamp', 'Faces', 'Status', 'Focus_Rate'])

print(f"📁 데이터: {csv_file}")
print()

frame_count = 0
focus_count = 0
away_count = 0
no_face_frames = 0
AWAY_THRESHOLD = 30

save_interval = 5
last_save = time.time()

print("🎬 시작! (Press 'q' to quit)")
print()

try:
    while True:
        ret, frame = camera.read()
        if not ret:
            print("⚠️  프레임 읽기 실패")
            continue
        
        frame_count += 1
        
        # 얼굴 인식 (최적화 설정)
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        
        faces = face_cascade.detectMultiScale(
            gray,
            scaleFactor=1.05,
            minNeighbors=3,
            minSize=(30, 30),
            flags=cv2.CASCADE_SCALE_IMAGE
        )
        
        num_faces = len(faces)
        face_detected = num_faces > 0
        
        # 집중도 판단
        if face_detected:
            no_face_frames = 0
            status = "집중"
            status_text = f"✅ 집중 중! (얼굴 {num_faces}개)"
            color = (0, 255, 0)
            GPIO.output(LED_PIN, GPIO.LOW)
            focus_count += 1
        else:
            no_face_frames += 1
            if no_face_frames > AWAY_THRESHOLD:
                status = "이탈"
                status_text = f"🚨 자리 이탈!"
                color = (0, 0, 255)
                GPIO.output(LED_PIN, GPIO.HIGH)
                away_count += 1
            else:
                status = "집중"
                status_text = f"⏳ 얼굴 찾는 중... {no_face_frames}/{AWAY_THRESHOLD}"
                color = (0, 255, 255)
                focus_count += 1
        
        # 얼굴에 네모
        for (x, y, w, h) in faces:
            cv2.rectangle(frame, (x, y), (x+w, y+h), color, 2)
        
        # 정보 표시
        focus_rate = (focus_count / frame_count) * 100 if frame_count > 0 else 0
        
        cv2.putText(frame, status_text, (10, 30),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.7, color, 2)
        cv2.putText(frame, f'Focus: {focus_rate:.1f}%', (10, 70),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
        cv2.putText(frame, f'Frames: {frame_count}', (10, 110),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (200, 200, 200), 2)
        
        cv2.imshow('Focus Monitor', frame)
        
        # 데이터 저장
        if time.time() - last_save >= save_interval:
            with open(csv_file, 'a', newline='') as f:
                writer = csv.writer(f)
                writer.writerow([
                    datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    num_faces,
                    status,
                    f"{focus_rate:.1f}"
                ])
            print(f"💾 {datetime.now().strftime('%H:%M:%S')} | 얼굴:{num_faces} | {status} | {focus_rate:.1f}%")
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
    print("=" * 70)
    print("📊 세션 통계")
    print("=" * 70)
    print(f"총 프레임: {frame_count}개")
    print(f"집중: {focus_count}회 ({focus_count/frame_count*100:.1f}%)")
    print(f"이탈: {away_count}회 ({away_count/frame_count*100:.1f}%)")
    print()
    print(f"📁 저장: {csv_file}")
    print("=" * 70)
