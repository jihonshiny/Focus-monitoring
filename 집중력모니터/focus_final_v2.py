import cv2
import RPi.GPIO as GPIO
import time
from datetime import datetime
import csv
import json
import warnings
from flask import Flask, Response, jsonify
import threading

warnings.filterwarnings('ignore')
GPIO.setwarnings(False)

LED_PIN = 17
AWAY_THRESHOLD = 30
SAVE_INTERVAL = 5

# ============================================================
# 🎯 집중력 모니터 클래스
# ============================================================
class FocusMonitor:
    def __init__(self):
        # GPIO 초기화
        self.gpio_ok = False
        try:
            GPIO.setmode(GPIO.BCM)
            GPIO.setup(LED_PIN, GPIO.OUT)
            GPIO.output(LED_PIN, GPIO.LOW)
            self.gpio_ok = True
        except Exception as e:
            print(f"⚠️  GPIO 경고 (무시 가능): {e}")

        # 얼굴 인식기 로드
        self.face_cascade = cv2.CascadeClassifier('haarcascade_frontalface_default.xml')
        if self.face_cascade.empty():
            raise FileNotFoundError("❌ 얼굴 인식 파일(haarcascade_frontalface_default.xml)을 찾을 수 없습니다!")

        # 카메라 자동 탐색
        print("🔍 카메라 찾는 중...")
        self.camera = None
        for cam_id in [0, 1, 2, 10, 11, 12, 13, 14]:
            test_cam = cv2.VideoCapture(cam_id)
            if test_cam.isOpened():
                ret, frame = test_cam.read()
                if ret:
                    self.camera = test_cam
                    print(f"✅ 카메라 연결 성공 (ID: {cam_id})")
                    break
                test_cam.release()

        if self.camera is None:
            raise RuntimeError("❌ 카메라를 찾을 수 없습니다!")

        self.camera.set(3, 640)
        self.camera.set(4, 480)

        # 통계 변수 초기화
        self.frame_count = 0
        self.focus_frames = 0
        self.away_frames = 0
        self.no_face_frames = 0
        self.focus_score = 50
        self.interruption_count = 0
        self.focus_sessions = []
        self.current_session_start = None

        # 파일 생성
        self.session_id = datetime.now().strftime("%Y%m%d_%H%M%S")
        self.csv_file = f'focus_log_{self.session_id}.csv'
        self.json_file = f'focus_stats_{self.session_id}.json'

        with open(self.csv_file, 'w', newline='') as f:
            writer = csv.writer(f)
            writer.writerow(['Timestamp', 'Face', 'Status', 'Score'])

        self.start_time = datetime.now()
        self.last_save = time.time()

        print("✅ 카메라 준비 완료")
        print("🌐 웹으로 접속: http://localhost:5000\n")

    # 얼굴 인식
    def detect_faces(self, frame):
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        faces = self.face_cascade.detectMultiScale(gray, 1.05, 3, minSize=(20, 20))
        return faces

    # 프레임 처리
    def process_frame(self, frame):
        self.frame_count += 1
        faces = self.detect_faces(frame)
        face_detected = len(faces) > 0

        # 상태 판단
        if face_detected:
            self.no_face_frames = 0
            status = "집중"
            color = (0, 255, 0)
            if self.gpio_ok:
                GPIO.output(LED_PIN, GPIO.LOW)
            self.focus_frames += 1

            if self.current_session_start is None:
                self.current_session_start = datetime.now()

            continuous_time = (datetime.now() - self.current_session_start).total_seconds()
            if continuous_time > 600:
                self.focus_score = min(100, self.focus_score + 0.05)
            elif continuous_time > 300:
                self.focus_score = min(100, self.focus_score + 0.03)
            elif continuous_time > 60:
                self.focus_score = min(100, self.focus_score + 0.01)
            status_text = f"✅ 집중! ({int(continuous_time)}초)"
        else:
            self.no_face_frames += 1
            if self.no_face_frames > AWAY_THRESHOLD:
                status = "이탈"
                color = (0, 0, 255)
                if self.gpio_ok:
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

                self.focus_score = max(0, self.focus_score - 0.1)
                status_text = "🚨 이탈!"
            else:
                status = "집중"
                color = (0, 255, 255)
                self.focus_frames += 1
                status_text = "✅ 집중 (찾는 중...)"

        # 얼굴 사각형 표시
        for (x, y, w, h) in faces:
            cv2.rectangle(frame, (x, y), (x + w, y + h), color, 2)

        # 통계 표시
        focus_rate = (self.focus_frames / self.frame_count) * 100 if self.frame_count > 0 else 0
        elapsed = (datetime.now() - self.start_time).total_seconds()
        cv2.putText(frame, status_text, (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.7, color, 2)
        cv2.putText(frame, f'Score: {self.focus_score:.1f}/100', (10, 70),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 0), 2)
        cv2.putText(frame, f'Focus: {focus_rate:.1f}%', (10, 110),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
        cv2.putText(frame, f'Time: {int(elapsed//60)}m {int(elapsed%60)}s', (10, 140),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)

        # 주기적 저장
        if time.time() - self.last_save >= SAVE_INTERVAL:
            with open(self.csv_file, 'a', newline='') as f:
                writer = csv.writer(f)
                writer.writerow([datetime.now().strftime("%Y-%m-%d %H:%M:%S"), face_detected, status, f"{self.focus_score:.1f}"])
            self.last_save = time.time()

        return frame

    # 영상 프레임 스트림
    def generate_frames(self):
        while True:
            ret, frame = self.camera.read()
            if not ret:
                continue
            frame = self.process_frame(frame)
            _, buffer = cv2.imencode('.jpg', frame)
            frame = buffer.tobytes()
            yield (b'--frame\r\nContent-Type: image/jpeg\r\n\r\n' + frame + b'\r\n')

    # 통계 제공
    def get_stats(self):
        focus_rate = (self.focus_frames / self.frame_count * 100) if self.frame_count > 0 else 0
        return {
            "score": round(self.focus_score, 1),
            "focus_rate": round(focus_rate, 1),
            "status": "집중" if self.focus_frames > 0 else "이탈"
        }


# ============================================================
# 🌐 Flask 서버 설정
# ============================================================
app = Flask(__name__)
monitor = FocusMonitor()

@app.route('/')
def index():
    return '''
    <html lang="ko">
    <head><meta charset="utf-8"><title>Focus Monitor</title></head>
    <body style="background:#111;color:white;text-align:center;">
    <h1>🎯 집중력 모니터 (웹 버전)</h1>
    <img src="/video_feed" width="640" height="480"><br>
    <div id="status"></div><div id="score"></div><div id="focus"></div>
    <script>
      async function updateStats(){
        const res = await fetch('/stats'); const d = await res.json();
        document.getElementById('status').innerHTML = "상태: "+d.status;
        document.getElementById('score').innerHTML = "점수: "+d.score;
        document.getElementById('focus').innerHTML = "집중률: "+d.focus_rate+"%";
      } setInterval(updateStats, 1000);
    </script></body></html>
    '''

@app.route('/video_feed')
def video_feed():
    return Response(monitor.generate_frames(), mimetype='multipart/x-mixed-replace; boundary=frame')

@app.route('/stats')
def stats():
    return jsonify(monitor.get_stats())

if __name__ == '__main__':
    print("🌐 Flask 서버 실행 중... http://localhost:5000")
    threading.Thread(target=lambda: app.run(host='0.0.0.0', port=5000, debug=False)).start()