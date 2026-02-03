import cv2
import RPi.GPIO as GPIO
import time
from datetime import datetime
import csv

LED_PIN = 17
GPIO.setmode(GPIO.BCM)
GPIO.setup(LED_PIN, GPIO.OUT)

# 얼굴 인식기 - 여러 개 사용!
face_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_frontalface_default.xml')
face_cascade_alt = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_frontalface_alt.xml')

camera = cv2.VideoCapture(0)
camera.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
camera.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
camera.set(cv2.CAP_PROP_FPS, 30)
camera.set(cv2.CAP_PROP_BRIGHTNESS, 0.6)  # 밝기 조절

print("=" * 70)
print("🎯 최적화된 집중력 모니터 (고감도)")
print("=" * 70)
print()
print("✅ 시작!")
print()

session_id = datetime.now().strftime("%Y%m%d_%H%M%S")
csv_file = f'focus_log_{session_id}.csv'

with open(csv_file, 'w', newline='') as f:
    writer = csv.writer(f)
    writer.writerow(['Timestamp', 'Face_Count', 'Face_Detected', 'Status', 'Focus_Rate'])

print(f"📁 데이터: {csv_file}")
print()

frame_count = 0
focus_count = 0
away_count = 0
no_face_frames = 0
AWAY_THRESHOLD = 30  # 30프레임(약 3초) 이상 얼굴 없으면 이탈

save_interval = 5
last_save = time.time()

# 화면 크기
frame_width = 640
frame_height = 480

try:
    while True:
        ret, frame = camera.read()
        if not ret:
            continue
        
        frame_count += 1
        
        # 밝기 자동 조절
        if frame_count % 30 == 0:
            brightness = cv2.mean(cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY))[0]
            if brightness < 60:
                frame = cv2.convertScaleAbs(frame, alpha=1.5, beta=30)
        
        # 얼굴 인식 (다중 스케일, 낮은 임계값)
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        
        # 방법 1: 기본 cascade
        faces1 = face_cascade.detectMultiScale(
            gray,
            scaleFactor=1.05,  # 1.3 → 1.05 (더 세밀하게)
            minNeighbors=3,     # 5 → 3 (더 민감하게)
            minSize=(20, 20),   # 작은 얼굴도 인식
            flags=cv2.CASCADE_SCALE_IMAGE
        )
        
        # 방법 2: 대체 cascade
        faces2 = face_cascade_alt.detectMultiScale(
            gray,
            scaleFactor=1.05,
            minNeighbors=3,
            minSize=(20, 20),
            flags=cv2.CASCADE_SCALE_IMAGE
        )
        
        # 두 결과 합치기
        all_faces = list(faces1) + list(faces2)
        
        # 중복 제거 (비슷한 위치는 하나로)
        if len(all_faces) > 0:
            unique_faces = []
            for face in all_faces:
                is_duplicate = False
                for existing in unique_faces:
                    if abs(face[0] - existing[0]) < 50 and abs(face[1] - existing[1]) < 50:
                        is_duplicate = True
                        break
                if not is_duplicate:
                    unique_faces.append(face)
            faces = unique_faces
        else:
            faces = []
        
        num_faces = len(faces)
        face_detected = num_faces > 0
        
        # 집중도 판단
        if face_detected:
            no_face_frames = 0
            status = "집중"
            status_text = "✅ 집중 중!"
            color = (0, 255, 0)
            GPIO.output(LED_PIN, GPIO.LOW)
            focus_count += 1
        else:
            no_face_frames += 1
            if no_face_frames > AWAY_THRESHOLD:
                status = "이탈"
                status_text = f"🚨 자리 이탈! ({no_face_frames}프레임)"
                color = (0, 0, 255)
                GPIO.output(LED_PIN, GPIO.HIGH)
                away_count += 1
            else:
                status = "집중"
                status_text = f"✅ 집중 중 (얼굴 찾는 중... {no_face_frames}/{AWAY_THRESHOLD})"
                color = (0, 255, 255)
                focus_count += 1
        
        # 얼굴에 네모 그리기
        for i, (x, y, w, h) in enumerate(faces):
            cv2.rectangle(frame, (x, y), (x+w, y+h), color, 2)
            cv2.putText(frame, f'Face #{i+1}', (x, y-10),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 2)
        
        # 통계 계산
        if frame_count > 0:
            focus_rate = (focus_count / frame_count) * 100
        else:
            focus_rate = 0
        
        # 화면 정보 표시
        cv2.putText(frame, status_text, (10, 30),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.7, color, 2)
        
        cv2.putText(frame, f'Faces: {num_faces}', (10, 60),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
        
        cv2.putText(frame, f'Focus: {focus_rate:.1f}%', (10, 90),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
        
        cv2.putText(frame, f'Frame: {frame_count}', (10, 120),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, (200, 200, 200), 2)
        
        # 디버그 정보
        cv2.putText(frame, f'No face: {no_face_frames}', (10, 450),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, (150, 150, 150), 1)
        
        cv2.imshow('Focus Monitor - Optimized', frame)
        
        # 데이터 저장
        if time.time() - last_save >= save_interval:
            with open(csv_file, 'a', newline='') as f:
                writer = csv.writer(f)
                writer.writerow([
                    datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    num_faces,
                    face_detected,
                    status,
                    f"{focus_rate:.1f}"
                ])
            print(f"💾 {datetime.now().strftime('%H:%M:%S')} | Faces:{num_faces} | {status} | {focus_rate:.1f}%")
            last_save = time.time()
        
        if cv2.waitKey(1) == ord('q'):
            break

except KeyboardInterrupt:
    print("\n종료 중...")

finally:
    camera.release()
    cv2.destroyAllWindows()
    GPIO.output(LED_PIN, GPIO.LOW)
    GPIO.cleanup()
    
    print()
    print("=" * 70)
    print("📊 최종 통계")
    print("=" * 70)
    print(f"총 프레임: {frame_count}개")
    print(f"집중: {focus_count}회 ({focus_count/frame_count*100:.1f}%)")
    print(f"이탈: {away_count}회 ({away_count/frame_count*100:.1f}%)")
    print()
    print(f"📁 데이터 저장: {csv_file}")
    print("=" * 70)
