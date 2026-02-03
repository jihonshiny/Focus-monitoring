import cv2
import RPi.GPIO as GPIO
import time
from datetime import datetime
import csv
import json
import warnings

warnings.filterwarnings('ignore')
GPIO.setwarnings(False)

LED_PIN = 17

print("=" * 70)
print("🎯 집중력 모니터 - 간단 버전")
print("=" * 70)
print()

# GPIO 설정
gpio_ok = False
try:
    GPIO.setmode(GPIO.BCM)
    GPIO.setup(LED_PIN, GPIO.OUT)
    GPIO.output(LED_PIN, GPIO.LOW)
    gpio_ok = True
    print("✅ GPIO 준비 완료")
except Exception as e:
    print(f"⚠️  GPIO 경고 (LED 작동 안 할 수 있음)")
    gpio_ok = False

# 얼굴 인식
face_cascade = cv2.CascadeClassifier('haarcascade_frontalface_default.xml')

if face_cascade.empty():
    print("❌ 얼굴 인식 파일을 찾을 수 없습니다!")
    print("   haarcascade_frontalface_default.xml 파일이 필요합니다.")
    exit(1)

print("✅ 얼굴 인식 준비 완료")

# 카메라
camera = None
for cam_id in [0, 1, 2, 10, 11, 12]:
    test_cam = cv2.VideoCapture(cam_id)
    if test_cam.isOpened():
        ret, frame = test_cam.read()
        if ret:
            camera = test_cam
            print(f"✅ 카메라 연결: /dev/video{cam_id}")
            break
        test_cam.release()

if camera is None:
    print("❌ 카메라를 찾을 수 없습니다!")
    print("   USB 연결을 확인하세요.")
    exit(1)
camera.set(3, 640)
camera.set(4, 480)

print("✅ 카메라 준비 완료")
print()
print("📌 'q' 키로 종료")
print()

# 파일
session_id = datetime.now().strftime("%Y%m%d_%H%M%S")
csv_file = f'focus_log_{session_id}.csv'
json_file = f'focus_stats_{session_id}.json'

with open(csv_file, 'w', newline='') as f:
    writer = csv.writer(f)
    writer.writerow(['Timestamp', 'Face', 'Status', 'Score'])

# 통계
frame_count = 0
focus_frames = 0
away_frames = 0
no_face_frames = 0
focus_score = 50
interruption_count = 0
focus_sessions = []
current_session_start = None

start_time = datetime.now()
last_save = time.time()

try:
    while True:
        ret, frame = camera.read()
        if not ret:
            continue
        
        frame_count += 1
        
        # 얼굴 인식
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        faces = face_cascade.detectMultiScale(gray, 1.05, 3, minSize=(20, 20))
        
        face_detected = len(faces) > 0
        
        # 상태 판단
        if face_detected:
            no_face_frames = 0
            status = "집중"
            color = (0, 255, 0)
            
            if gpio_ok:
                try:
                    GPIO.output(LED_PIN, GPIO.LOW)
                except:
                    pass
            
            focus_frames += 1
            
            if current_session_start is None:
                current_session_start = datetime.now()
            
            continuous_time = (datetime.now() - current_session_start).total_seconds()
            
            # 점수 증가
            if continuous_time > 600:
                focus_score = min(100, focus_score + 0.05)
            elif continuous_time > 300:
                focus_score = min(100, focus_score + 0.03)
            elif continuous_time > 60:
                focus_score = min(100, focus_score + 0.01)
            
            status_text = f"✅ 집중! ({int(continuous_time)}초)"
            
        else:
            no_face_frames += 1
            
            if no_face_frames > 30:
                status = "이탈"
                color = (0, 0, 255)
                
                if gpio_ok:
                    try:
                        GPIO.output(LED_PIN, GPIO.HIGH)
                    except:
                        pass
                
                away_frames += 1
                
                # 세션 종료
                if current_session_start:
                    duration = (datetime.now() - current_session_start).total_seconds()
                    if duration > 10:
                        focus_sessions.append({
                            'start': current_session_start.strftime("%H:%M:%S"),
                            'duration': int(duration)
                        })
                    current_session_start = None
                    interruption_count += 1
                
                # 점수 감소
                focus_score = max(0, focus_score - 0.1)
                status_text = "🚨 이탈!"
            else:
                status = "집중"
                color = (0, 255, 255)
                focus_frames += 1
                status_text = "✅ 집중 (찾는 중...)"
        
        # 얼굴 표시
        for (x, y, w, h) in faces:
            cv2.rectangle(frame, (x, y), (x+w, y+h), color, 2)
        
        # 통계
        focus_rate = (focus_frames / frame_count) * 100 if frame_count > 0 else 0
        elapsed = (datetime.now() - start_time).total_seconds()
        
        # 화면 표시
        cv2.putText(frame, status_text, (10, 30),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.7, color, 2)
        cv2.putText(frame, f'Score: {focus_score:.1f}/100', (10, 70),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 0), 2)
        cv2.putText(frame, f'Focus: {focus_rate:.1f}%', (10, 110),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
        cv2.putText(frame, f'Time: {int(elapsed//60)}m {int(elapsed%60)}s', (10, 140),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
        
        cv2.imshow('Focus Monitor', frame)
        
        # 데이터 저장 (5초마다)
        if time.time() - last_save >= 5:
            with open(csv_file, 'a', newline='') as f:
                writer = csv.writer(f)
                writer.writerow([
                    datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    face_detected,
                    status,
                    f"{focus_score:.1f}"
                ])
            print(f"💾 {datetime.now().strftime('%H:%M:%S')} | "
                  f"점수:{focus_score:.1f} | 집중:{focus_rate:.1f}%")
            last_save = time.time()
        
        if cv2.waitKey(1) == ord('q'):
            break

except KeyboardInterrupt:
    print("\n종료 중...")

finally:
    # 마지막 세션 저장
    if current_session_start:
        duration = (datetime.now() - current_session_start).total_seconds()
        if duration > 10:
            focus_sessions.append({
                'start': current_session_start.strftime("%H:%M:%S"),
                'duration': int(duration)
            })
    
    camera.release()
    cv2.destroyAllWindows()
    
    if gpio_ok:
        try:
            GPIO.output(LED_PIN, GPIO.LOW)
            GPIO.cleanup()
        except:
            pass
    
    # 최종 통계
    end_time = datetime.now()
    total_duration = (end_time - start_time).total_seconds()
    focus_rate = (focus_frames / frame_count * 100) if frame_count > 0 else 0
    away_rate = (away_frames / frame_count * 100) if frame_count > 0 else 0
    
    # JSON 저장
    stats = {
        'session_id': session_id,
        'start_time': start_time.strftime("%Y-%m-%d %H:%M:%S"),
        'end_time': end_time.strftime("%Y-%m-%d %H:%M:%S"),
        'total_duration_minutes': round(total_duration / 60, 1),
        'frames_processed': frame_count,
        'focus_rate': round(focus_rate, 1),
        'away_rate': round(away_rate, 1),
        'final_score': round(focus_score, 1),
        'interruptions': interruption_count,
        'focus_sessions': focus_sessions,
        'longest_session': max([s['duration'] for s in focus_sessions]) if focus_sessions else 0,
        'average_session': round(sum([s['duration'] for s in focus_sessions]) / len(focus_sessions), 1) if focus_sessions else 0
    }
    
    with open(json_file, 'w', encoding='utf-8') as f:
        json.dump(stats, f, indent=2, ensure_ascii=False)
    
    # 출력
    print()
    print("=" * 70)
    print("📊 세션 통계")
    print("=" * 70)
    print(f"⏱️  총 시간: {stats['total_duration_minutes']}분")
    print(f"✅ 집중률: {stats['focus_rate']}%")
    print(f"🚨 이탈률: {stats['away_rate']}%")
    print(f"⭐ 최종 점수: {stats['final_score']}/100")
    print(f"🔄 중단: {stats['interruptions']}회")
    print(f"📝 세션: {len(stats['focus_sessions'])}개")
    if stats['focus_sessions']:
        print(f"⏰ 최장: {stats['longest_session']}초")
        print(f"📊 평균: {stats['average_session']}초")
    print()
    print(f"📁 CSV: {csv_file}")
    print(f"📁 JSON: {json_file}")
    print("=" * 70)
