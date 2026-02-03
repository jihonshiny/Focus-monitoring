import cv2
import RPi.GPIO as GPIO
import time
from datetime import datetime, timedelta
import csv
import json

LED_PIN = 17
GPIO.setmode(GPIO.BCM)
GPIO.setup(LED_PIN, GPIO.OUT)

# 얼굴 인식
face_cascade = cv2.CascadeClassifier('haarcascade_frontalface_default.xml')
face_cascade_alt = cv2.CascadeClassifier('haarcascade_frontalface_alt.xml')

camera = cv2.VideoCapture(0)
camera.set(cv2.CAP_PROP_FRAME)
camera.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
camera.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
camera.set(cv2.CAP_PROP_FPS, 30)

print("=" * 70)
print("🎯 고급 집중력 모니터 - 점수 시스템")
print("=" * 70)
print()
print("✅ 시작!")
print()

# 세션 정보
session_id = datetime.now().strftime("%Y%m%d_%H%M%S")
csv_file = f'focus_log_{session_id}.csv'
json_file = f'focus_stats_{session_id}.json'

# CSV 헤더
with open(csv_file, 'w', newline='') as f:
    writer = csv.writer(f)
    writer.writerow(['Timestamp', 'Face', 'Status', 'Focus_Score', 'Continuous_Time', 'Interruptions'])

print(f"📁 CSV: {csv_file}")
print(f"📁 JSON: {json_file}")
print()

# 통계 변수
frame_count = 0
focus_frames = 0
away_frames = 0
no_face_frames = 0

# 점수 관련
focus_score = 50  # 초기 점수
continuous_focus_start = None
total_focus_time = 0
interruption_count = 0
last_status = None

# 연속 집중 시간 기록
focus_sessions = []
current_session_start = None

# 저장 간격
save_interval = 5
last_save = time.time()

AWAY_THRESHOLD = 30

try:
    start_time = datetime.now()
    
    while True:
        ret, frame = camera.read()
        if not ret:
            continue
        
        frame_count += 1
        
        # 밝기 조절
        if frame_count % 30 == 0:
            brightness = cv2.mean(cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY))[0]
            if brightness < 60:
                frame = cv2.convertScaleAbs(frame, alpha=1.5, beta=30)
        
        # 얼굴 인식
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        
        faces1 = face_cascade.detectMultiScale(gray, scaleFactor=1.05, minNeighbors=3, minSize=(20, 20))
        faces2 = face_cascade_alt.detectMultiScale(gray, scaleFactor=1.05, minNeighbors=3, minSize=(20, 20))
        
        all_faces = list(faces1) + list(faces2)
        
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
        
        # 상태 판단
        if face_detected:
            no_face_frames = 0
            status = "집중"
            color = (0, 255, 0)
            GPIO.output(LED_PIN, GPIO.LOW)
            focus_frames += 1
            
            # 연속 집중 시간 계산
            if current_session_start is None:
                current_session_start = datetime.now()
            
            continuous_time = (datetime.now() - current_session_start).total_seconds()
            
            # 점수 계산
            if continuous_time > 600:  # 10분 이상
                focus_score = min(100, focus_score + 0.05)
            elif continuous_time > 300:  # 5분 이상
                focus_score = min(100, focus_score + 0.03)
            elif continuous_time > 60:  # 1분 이상
                focus_score = min(100, focus_score + 0.01)
            
            status_text = f"✅ 집중 중! ({int(continuous_time)}초)"
            
        else:
            no_face_frames += 1
            
            if no_face_frames > AWAY_THRESHOLD:
                status = "이탈"
                color = (0, 0, 255)
                GPIO.output(LED_PIN, GPIO.HIGH)
                away_frames += 1
                
                # 집중 세션 종료
                if current_session_start is not None:
                    session_duration = (datetime.now() - current_session_start).total_seconds()
                    if session_duration > 10:  # 10초 이상만 기록
                        focus_sessions.append({
                            'start': current_session_start.strftime("%H:%M:%S"),
                            'duration': int(session_duration)
                        })
                    current_session_start = None
                    interruption_count += 1
                
                # 점수 감소
                focus_score = max(0, focus_score - 0.1)
                
                status_text = f"🚨 자리 이탈! (-{no_face_frames})"
            else:
                status = "집중"
                color = (0, 255, 255)
                focus_frames += 1
                status_text = f"✅ 집중 (얼굴 찾는 중...)"
        
        # 중단 횟수에 따른 페널티
        if interruption_count > 20:
            focus_score = max(0, focus_score - 0.02)
        elif interruption_count > 10:
            focus_score = max(0, focus_score - 0.01)
        
        # 점수 범위 제한
        focus_score = max(0, min(100, focus_score))
        
        # 얼굴 네모 그리기
        for i, (x, y, w, h) in enumerate(faces):
            cv2.rectangle(frame, (x, y), (x+w, y+h), color, 2)
        
        # 통계 계산
        if frame_count > 0:
            focus_rate = (focus_frames / frame_count) * 100
            away_rate = (away_frames / frame_count) * 100
        else:
            focus_rate = 0
            away_rate = 0
        
        # 화면 정보 표시
        cv2.putText(frame, status_text, (10, 30),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.7, color, 2)
        
        cv2.putText(frame, f'Score: {focus_score:.1f}/100', (10, 70),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 0), 2)
        
        cv2.putText(frame, f'Focus: {focus_rate:.1f}%', (10, 110),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
        
        cv2.putText(frame, f'Interruptions: {interruption_count}', (10, 140),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
        
        cv2.putText(frame, f'Sessions: {len(focus_sessions)}', (10, 170),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
        
        # 경과 시간
        elapsed = (datetime.now() - start_time).total_seconds()
        cv2.putText(frame, f'Time: {int(elapsed//60)}m {int(elapsed%60)}s', (10, 450),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (200, 200, 200), 2)
        
        cv2.imshow('Focus Monitor - Advanced', frame)
        
        # 데이터 저장
        if time.time() - last_save >= save_interval:
            continuous_time = 0
            if current_session_start:
                continuous_time = (datetime.now() - current_session_start).total_seconds()
            
            with open(csv_file, 'a', newline='') as f:
                writer = csv.writer(f)
                writer.writerow([
                    datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    face_detected,
                    status,
                    f"{focus_score:.1f}",
                    f"{continuous_time:.0f}",
                    interruption_count
                ])
            
            print(f"💾 {datetime.now().strftime('%H:%M:%S')} | Score:{focus_score:.1f} | {status} | {focus_rate:.1f}%")
            last_save = time.time()
        
        if cv2.waitKey(1) == ord('q'):
            break

except KeyboardInterrupt:
    print("\n종료 중...")

finally:
    # 마지막 세션 저장
    if current_session_start is not None:
        session_duration = (datetime.now() - current_session_start).total_seconds()
        if session_duration > 10:
            focus_sessions.append({
                'start': current_session_start.strftime("%H:%M:%S"),
                'duration': int(session_duration)
            })
    
    camera.release()
    cv2.destroyAllWindows()
    GPIO.output(LED_PIN, GPIO.LOW)
    GPIO.cleanup()
    
    # 최종 통계
    end_time = datetime.now()
    total_duration = (end_time - start_time).total_seconds()
    total_focus_seconds = (focus_frames / 30) if frame_count > 0 else 0  # 30fps 기준
    
    # JSON 통계 저장
    stats = {
        'session_id': session_id,
        'start_time': start_time.strftime("%Y-%m-%d %H:%M:%S"),
        'end_time': end_time.strftime("%Y-%m-%d %H:%M:%S"),
        'total_duration_seconds': int(total_duration),
        'total_duration_minutes': round(total_duration / 60, 1),
        'frames_processed': frame_count,
        'focus_frames': focus_frames,
        'away_frames': away_frames,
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
    
    # 화면 출력
    print()
    print("=" * 70)
    print("📊 세션 최종 통계")
    print("=" * 70)
    print(f"⏱️  총 시간: {int(total_duration//60)}분 {int(total_duration%60)}초")
    print(f"✅ 집중률: {focus_rate:.1f}%")
    print(f"🚨 이탈률: {away_rate:.1f}%")
    print(f"⭐ 최종 점수: {focus_score:.1f}/100")
    print(f"🔄 중단 횟수: {interruption_count}회")
    print(f"📝 집중 세션: {len(focus_sessions)}회")
    if focus_sessions:
        print(f"⏰ 최장 집중: {max([s['duration'] for s in focus_sessions])}초")
        print(f"📊 평균 집중: {round(sum([s['duration'] for s in focus_sessions]) / len(focus_sessions), 1)}초")
    print()
    print(f"📁 CSV 데이터: {csv_file}")
    print(f"📁 JSON 통계: {json_file}")
    print("=" * 70)
