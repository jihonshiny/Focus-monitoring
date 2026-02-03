import cv2
import RPi.GPIO as GPIO
import time
from datetime import datetime
import csv
import json
import sys

# ========== 설정 ==========
LED_PIN = 17
AWAY_THRESHOLD = 30  # 30프레임(약 3초) 후 이탈 판정
SAVE_INTERVAL = 5    # 5초마다 저장
# ==========================

class FocusMonitor:
    def __init__(self):
        # GPIO 설정
        GPIO.setmode(GPIO.BCM)
        GPIO.setup(LED_PIN, GPIO.OUT)
        GPIO.output(LED_PIN, GPIO.LOW)
        
        # 얼굴 인식
        self.face_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_frontalface_default.xml')
        self.face_cascade_alt = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_frontalface_alt.xml')
        
        # 카메라
        self.camera = cv2.VideoCapture(0)
        self.camera.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
        self.camera.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
        self.camera.set(cv2.CAP_PROP_FPS, 30)
        
        # 통계
        self.frame_count = 0
        self.focus_frames = 0
        self.away_frames = 0
        self.no_face_frames = 0
        
        # 점수
        self.focus_score = 50
        self.interruption_count = 0
        self.focus_sessions = []
        self.current_session_start = None
        
        # 파일
        self.session_id = datetime.now().strftime("%Y%m%d_%H%M%S")
        self.csv_file = f'focus_log_{self.session_id}.csv'
        self.json_file = f'focus_stats_{self.session_id}.json'
        
        # CSV 헤더
        with open(self.csv_file, 'w', newline='') as f:
            writer = csv.writer(f)
            writer.writerow(['Timestamp', 'Face', 'Status', 'Score', 'Continuous', 'Interruptions'])
        
        self.start_time = datetime.now()
        self.last_save = time.time()
    
    def detect_faces(self, frame):
        """얼굴 인식"""
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        
        faces1 = self.face_cascade.detectMultiScale(
            gray, scaleFactor=1.05, minNeighbors=3, minSize=(20, 20)
        )
        faces2 = self.face_cascade_alt.detectMultiScale(
            gray, scaleFactor=1.05, minNeighbors=3, minSize=(20, 20)
        )
        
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
            return unique_faces
        return []
    
    def update_score(self, continuous_time, is_focused):
        """점수 업데이트"""
        if is_focused:
            if continuous_time > 600:
                self.focus_score = min(100, self.focus_score + 0.05)
            elif continuous_time > 300:
                self.focus_score = min(100, self.focus_score + 0.03)
            elif continuous_time > 60:
                self.focus_score = min(100, self.focus_score + 0.01)
        else:
            self.focus_score = max(0, self.focus_score - 0.1)
        
        if self.interruption_count > 20:
            self.focus_score = max(0, self.focus_score - 0.02)
        elif self.interruption_count > 10:
            self.focus_score = max(0, self.focus_score - 0.01)
        
        self.focus_score = max(0, min(100, self.focus_score))
    
    def save_data(self, face_detected, status, continuous_time):
        """데이터 저장"""
        with open(self.csv_file, 'a', newline='') as f:
            writer = csv.writer(f)
            writer.writerow([
                datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                face_detected,
                status,
                f"{self.focus_score:.1f}",
                f"{continuous_time:.0f}",
                self.interruption_count
            ])
        
        elapsed = (datetime.now() - self.start_time).total_seconds()
        focus_rate = (self.focus_frames / self.frame_count * 100) if self.frame_count > 0 else 0
        
        print(f"💾 {datetime.now().strftime('%H:%M:%S')} | "
              f"경과:{int(elapsed//60)}분 | "
              f"점수:{self.focus_score:.1f} | "
              f"집중:{focus_rate:.1f}%")
    
    def save_final_stats(self):
        """최종 통계 저장"""
        if self.current_session_start:
            duration = (datetime.now() - self.current_session_start).total_seconds()
            if duration > 10:
                self.focus_sessions.append({
                    'start': self.current_session_start.strftime("%H:%M:%S"),
                    'duration': int(duration)
                })
        
        end_time = datetime.now()
        total_duration = (end_time - self.start_time).total_seconds()
        focus_rate = (self.focus_frames / self.frame_count * 100) if self.frame_count > 0 else 0
        away_rate = (self.away_frames / self.frame_count * 100) if self.frame_count > 0 else 0
        
        stats = {
            'session_id': self.session_id,
            'start_time': self.start_time.strftime("%Y-%m-%d %H:%M:%S"),
            'end_time': end_time.strftime("%Y-%m-%d %H:%M:%S"),
            'total_duration_minutes': round(total_duration / 60, 1),
            'frames_processed': self.frame_count,
            'focus_rate': round(focus_rate, 1),
            'away_rate': round(away_rate, 1),
            'final_score': round(self.focus_score, 1),
            'interruptions': self.interruption_count,
            'focus_sessions': self.focus_sessions,
            'longest_session': max([s['duration'] for s in self.focus_sessions]) if self.focus_sessions else 0,
            'average_session': round(sum([s['duration'] for s in self.focus_sessions]) / len(self.focus_sessions), 1) if self.focus_sessions else 0
        }
        
        with open(self.json_file, 'w', encoding='utf-8') as f:
            json.dump(stats, f, indent=2, ensure_ascii=False)
        
        return stats
    
    def run(self):
        """메인 실행"""
        print("=" * 70)
        print("🎯 집중력 모니터 - 최종 버전")
        print("=" * 70)
        print()
        print("✅ 시작!")
        print("📌 'q' 키를 누르면 종료됩니다")
        print("📌 'p' 키를 누르면 일시정지/재개")
        print()
        
        paused = False
        
        try:
            while True:
                if not paused:
                    ret, frame = self.camera.read()
                    if not ret:
                        continue
                    
                    self.frame_count += 1
                    
                    # 밝기 조절
                    if self.frame_count % 30 == 0:
                        brightness = cv2.mean(cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY))[0]
                        if brightness < 60:
                            frame = cv2.convertScaleAbs(frame, alpha=1.5, beta=30)
                    
                    # 얼굴 인식
                    faces = self.detect_faces(frame)
                    num_faces = len(faces)
                    face_detected = num_faces > 0
                    
                    # 상태 판단
                    if face_detected:
                        self.no_face_frames = 0
                        status = "집중"
                        color = (0, 255, 0)
                        GPIO.output(LED_PIN, GPIO.LOW)
                        self.focus_frames += 1
                        
                        if self.current_session_start is None:
                            self.current_session_start = datetime.now()
                        
                        continuous_time = (datetime.now() - self.current_session_start).total_seconds()
                        self.update_score(continuous_time, True)
                        status_text = f"✅ 집중 중! ({int(continuous_time)}초)"
                        
                    else:
                        self.no_face_frames += 1
                        
                        if self.no_face_frames > AWAY_THRESHOLD:
                            status = "이탈"
                            color = (0, 0, 255)
                            GPIO.output(LED_PIN, GPIO.HIGH)
                            self.away_frames += 1
                            
                            if self.current_session_start:
                                duration = (datetime.now() - self.current_session_start).total_seconds()
                                if duration > 10:
                                    self.focus_sessions.append({
                                        'start': self.current_session_start.strftime("%H:%M:%S"),
                                        'duration': int(duration)
                                    })
                                self.current_session_start = None
                                self.interruption_count += 1
                            
                            self.update_score(0, False)
                            status_text = f"🚨 자리 이탈!"
                        else:
                            status = "집중"
                            color = (0, 255, 255)
                            self.focus_frames += 1
                            status_text = "✅ 집중 (얼굴 찾는 중...)"
                    
                    # 얼굴 표시
                    for (x, y, w, h) in faces:
                        cv2.rectangle(frame, (x, y), (x+w, y+h), color, 2)
                    
                    # 통계
                    focus_rate = (self.focus_frames / self.frame_count) * 100
                    elapsed = (datetime.now() - self.start_time).total_seconds()
                    
                    # 화면 표시
                    cv2.putText(frame, status_text, (10, 30),
                                cv2.FONT_HERSHEY_SIMPLEX, 0.7, color, 2)
                    cv2.putText(frame, f'Score: {self.focus_score:.1f}/100', (10, 70),
                                cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 0), 2)
                    cv2.putText(frame, f'Focus: {focus_rate:.1f}%', (10, 110),
                                cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
                    cv2.putText(frame, f'Time: {int(elapsed//60)}m {int(elapsed%60)}s', (10, 140),
                                cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
                    cv2.putText(frame, f'Interruptions: {self.interruption_count}', (10, 170),
                                cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)
                    
                    cv2.imshow('Focus Monitor Final', frame)
                    
                    # 데이터 저장
                    if time.time() - self.last_save >= SAVE_INTERVAL:
                        continuous_time = 0
                        if self.current_session_start:
                            continuous_time = (datetime.now() - self.current_session_start).total_seconds()
                        self.save_data(face_detected, status, continuous_time)
                        self.last_save = time.time()
                
                # 키 입력
                key = cv2.waitKey(1)
                if key == ord('q'):
                    break
                elif key == ord('p'):
                    paused = not paused
                    if paused:
                        print("⏸️  일시정지")
                    else:
                        print("▶️  재개")
        
        except KeyboardInterrupt:
            print("\n종료 중...")
        
        finally:
            self.cleanup()
    
    def cleanup(self):
        """정리"""
        self.camera.release()
        cv2.destroyAllWindows()
        GPIO.output(LED_PIN, GPIO.LOW)
        GPIO.cleanup()
        
        stats = self.save_final_stats()
        
        print()
        print("=" * 70)
        print("📊 세션 최종 통계")
        print("=" * 70)
        print(f"⏱️  총 시간: {stats['total_duration_minutes']}분")
        print(f"✅ 집중률: {stats['focus_rate']}%")
        print(f"🚨 이탈률: {stats['away_rate']}%")
        print(f"⭐ 최종 점수: {stats['final_score']}/100")
        print(f"🔄 중단 횟수: {stats['interruptions']}회")
        print(f"📝 집중 세션: {len(stats['focus_sessions'])}개")
        if stats['focus_sessions']:
            print(f"⏰ 최장 집중: {stats['longest_session']}초 ({stats['longest_session']//60}분)")
            print(f"📊 평균 집중: {stats['average_session']}초")
        print()
        print(f"📁 CSV: {self.csv_file}")
        print(f"📁 JSON: {self.json_file}")
        print("=" * 70)
        print()
        print("💡 리포트를 보려면: python3 generate_report.py")
        print("=" * 70)

if __name__ == "__main__":
    try:
        monitor = FocusMonitor()
        monitor.run()
    except Exception as e:
        print(f"❌ 에러 발생: {e}")
        GPIO.cleanup()
