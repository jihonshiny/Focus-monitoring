import cv2
import time
from datetime import datetime
import csv
import json
import warnings
from flask import Flask, Response, jsonify
import threading
import numpy as np
from PIL import ImageFont, ImageDraw, Image
from collections import deque

# RPi.GPIO 선택적 import
try:
    import RPi.GPIO as GPIO
    gpio_available = True
except ImportError:
    gpio_available = False

warnings.filterwarnings('ignore')
if gpio_available:
    GPIO.setwarnings(False)

# 시스템 설정
LED_PIN = 17
AWAY_THRESHOLD = 30
SAVE_INTERVAL = 5

class FocusMonitor:
    """AI 기반 집중력 모니터링 시스템"""
    
    def __init__(self):
        print("=" * 60)
        print("AI 집중력 모니터링 시스템 v3.0")
        print("=" * 60)
        
        # 한글 폰트 설정
        self.font = None
        try:
            self.font = ImageFont.truetype("malgun.ttf", 18)
            self.font_small = ImageFont.truetype("malgun.ttf", 14)
            print("[OK] 한글 폰트 로드 완료")
        except:
            try:
                self.font = ImageFont.truetype("/usr/share/fonts/truetype/nanum/NanumGothic.ttf", 18)
                self.font_small = ImageFont.truetype("/usr/share/fonts/truetype/nanum/NanumGothic.ttf", 14)
                print("[OK] 한글 폰트 로드 완료")
            except:
                self.font = ImageFont.load_default()
                self.font_small = ImageFont.load_default()
        
        # GPIO 초기화
        self.gpio_ok = False
        if gpio_available:
            try:
                GPIO.setmode(GPIO.BCM)
                GPIO.setup(LED_PIN, GPIO.OUT)
                GPIO.output(LED_PIN, GPIO.LOW)
                self.gpio_ok = True
                print("[OK] GPIO 초기화 완료")
            except Exception as e:
                print(f"[WARNING] GPIO 초기화 실패: {e}")
        
        # 얼굴 인식 모델
        self.face_cascade = cv2.CascadeClassifier('haarcascade_frontalface_default.xml')
        if self.face_cascade.empty():
            raise FileNotFoundError("얼굴 인식 파일을 찾을 수 없습니다")
        print("[OK] 얼굴 인식 모델 로드 완료")
        
        # 눈 인식 모델
        self.eye_cascade = cv2.CascadeClassifier('haarcascade_eye.xml')
        if self.eye_cascade.empty():
            print("[WARNING] 눈 인식 파일이 없습니다. 얼굴 인식만 사용합니다.")
            self.use_eye_detection = False
        else:
            self.use_eye_detection = True
            print("[OK] 눈 인식 모델 로드 완료")
        
        # 상반신 인식 모델
        self.upper_body_cascade = cv2.CascadeClassifier('haarcascade_upperbody.xml')
        if self.upper_body_cascade.empty():
            print("[WARNING] 상반신 인식 파일이 없습니다. 얼굴/눈 인식만 사용합니다.")
            self.use_body_detection = False
        else:
            self.use_body_detection = True
            print("[OK] 상반신 인식 모델 로드 완료")
        
        # 카메라 연결
        print("[INFO] 카메라 탐색 중...")
        self.camera = None
        for cam_id in [0, 1, 2, 10, 11, 12, 13, 14]:
            test_cam = cv2.VideoCapture(cam_id)
            if test_cam.isOpened():
                ret, frame = test_cam.read()
                if ret:
                    self.camera = test_cam
                    print(f"[OK] 카메라 연결 완료 (ID: {cam_id})")
                    break
                test_cam.release()
        
        if self.camera is None:
            raise RuntimeError("카메라를 찾을 수 없습니다")
        
        self.camera.set(3, 640)
        self.camera.set(4, 480)
        
        # 통계 변수
        self.frame_count = 0
        self.focus_frames = 0
        self.away_frames = 0
        self.no_face_frames = 0
        self.focus_score = 50.0
        self.posture_score = 100.0
        self.interruption_count = 0
        self.focus_sessions = []
        self.current_session_start = None
        
        # 실시간 그래프 데이터 (최근 60초)
        self.score_history = deque(maxlen=60)
        self.posture_history = deque(maxlen=60)
        
        # 감지 상태
        self.eyes_closed_count = 0
        self.eyes_detected = False
        self.body_detected = False
        
        # 데이터 파일 설정
        self.session_id = datetime.now().strftime("%Y%m%d_%H%M%S")
        self.csv_file = f'focus_log_{self.session_id}.csv'
        self.json_file = f'focus_stats_{self.session_id}.json'
        
        with open(self.csv_file, 'w', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            writer.writerow(['시간', '얼굴', '눈', '상반신', '상태', '집중점수', '자세점수'])
        
        self.start_time = datetime.now()
        self.last_save = time.time()
        self.last_graph_update = time.time()
        
        print("[OK] 시스템 준비 완료")
        print(f"[INFO] 웹 인터페이스: http://localhost:5000")
        print("=" * 60)
        print()
    
    def put_korean_text(self, img, text, position, font, color):
        """한글 텍스트를 이미지에 추가"""
        img_pil = Image.fromarray(cv2.cvtColor(img, cv2.COLOR_BGR2RGB))
        draw = ImageDraw.Draw(img_pil)
        draw.text(position, text, font=font, fill=color)
        return cv2.cvtColor(np.array(img_pil), cv2.COLOR_RGB2BGR)
    
    def detect_all(self, frame):
        """얼굴, 눈, 상반신 감지"""
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        
        # 얼굴 감지
        faces = self.face_cascade.detectMultiScale(gray, 1.05, 3, minSize=(30, 30))
        
        # 눈 감지
        eyes = []
        if self.use_eye_detection and len(faces) > 0:
            for (x, y, w, h) in faces:
                roi_gray = gray[y:y+h, x:x+w]
                detected_eyes = self.eye_cascade.detectMultiScale(roi_gray, 1.1, 5, minSize=(15, 15))
                for (ex, ey, ew, eh) in detected_eyes:
                    eyes.append((x+ex, y+ey, ew, eh))
        
        # 상반신 감지
        bodies = []
        if self.use_body_detection:
            bodies = self.upper_body_cascade.detectMultiScale(gray, 1.1, 3, minSize=(50, 50))
        
        return faces, eyes, bodies
    
    def process_frame(self, frame):
        """프레임 처리 및 상태 업데이트"""
        self.frame_count += 1
        faces, eyes, bodies = self.detect_all(frame)
        
        face_detected = len(faces) > 0
        self.eyes_detected = len(eyes) >= 2
        self.body_detected = len(bodies) > 0
        
        # 상태 판단 로직
        if face_detected:
            self.no_face_frames = 0
            
            # 눈 감김 체크
            if self.use_eye_detection:
                if not self.eyes_detected:
                    self.eyes_closed_count += 1
                else:
                    self.eyes_closed_count = 0
            
            # 자세 체크
            if self.use_body_detection and len(faces) > 0:
                face_area = faces[0][2] * faces[0][3]
                if face_area < 5000:
                    self.posture_score = max(0, self.posture_score - 0.05)
                else:
                    self.posture_score = min(100, self.posture_score + 0.02)
            
            # 졸음 감지
            if self.use_eye_detection and self.eyes_closed_count > 5:
                status = "졸음"
                color = (0, 165, 255)
                color_rgb = (255, 165, 0)
                self.away_frames += 1
                self.focus_score = max(0, self.focus_score - 0.15)
                status_text = "졸음 감지"
            else:
                status = "집중"
                color = (0, 255, 0)
                color_rgb = (0, 255, 0)
                
                if self.gpio_ok:
                    GPIO.output(LED_PIN, GPIO.LOW)
                
                self.focus_frames += 1
                
                if self.current_session_start is None:
                    self.current_session_start = datetime.now()
                
                continuous_time = (datetime.now() - self.current_session_start).total_seconds()
                
                # 점수 계산
                if continuous_time > 600:
                    self.focus_score = min(100, self.focus_score + 0.05)
                elif continuous_time > 300:
                    self.focus_score = min(100, self.focus_score + 0.03)
                elif continuous_time > 60:
                    self.focus_score = min(100, self.focus_score + 0.01)
                
                status_text = f"집중 중 ({int(continuous_time)}초)"
        
        elif self.body_detected:
            # 얼굴은 없지만 상반신이 있음
            self.no_face_frames += 1
            
            if self.no_face_frames > 15:
                status = "자세불량"
                color = (0, 255, 255)
                color_rgb = (255, 255, 0)
                self.away_frames += 1
                self.focus_score = max(0, self.focus_score - 0.08)
                self.posture_score = max(0, self.posture_score - 0.1)
                status_text = "자세 불량"
            else:
                status = "집중"
                color = (0, 255, 255)
                color_rgb = (255, 255, 0)
                self.focus_frames += 1
                status_text = "얼굴 탐색 중"
        
        else:
            # 완전 이탈
            self.no_face_frames += 1
            
            if self.no_face_frames > AWAY_THRESHOLD:
                status = "이탈"
                color = (0, 0, 255)
                color_rgb = (255, 0, 0)
                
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
                self.posture_score = max(0, self.posture_score - 0.15)
                status_text = "화면 이탈"
            else:
                status = "탐색"
                color = (128, 128, 128)
                color_rgb = (128, 128, 128)
                self.focus_frames += 1
                status_text = "사용자 탐색 중"
        
        # 시각화
        for (x, y, w, h) in faces:
            cv2.rectangle(frame, (x, y), (x + w, y + h), color, 2)
        
        for (ex, ey, ew, eh) in eyes:
            cv2.rectangle(frame, (ex, ey), (ex + ew, ey + eh), (255, 255, 255), 1)
        
        for (bx, by, bw, bh) in bodies:
            cv2.rectangle(frame, (bx, by), (bx + bw, by + bh), (150, 150, 150), 1)
        
        # 통계 계산
        focus_rate = (self.focus_frames / self.frame_count) * 100 if self.frame_count > 0 else 0
        
        # 그래프 데이터 업데이트
        if time.time() - self.last_graph_update >= 1:
            self.score_history.append(self.focus_score)
            self.posture_history.append(self.posture_score)
            self.last_graph_update = time.time()
        
        # 한글 텍스트
        frame = self.put_korean_text(frame, status_text, (10, 10), self.font, color_rgb)
        frame = self.put_korean_text(frame, f'집중: {self.focus_score:.1f}', (10, 40), self.font, (255, 255, 255))
        frame = self.put_korean_text(frame, f'자세: {self.posture_score:.1f}', (10, 68), self.font_small, (200, 200, 255))
        
        # 데이터 저장
        if time.time() - self.last_save >= SAVE_INTERVAL:
            with open(self.csv_file, 'a', newline='', encoding='utf-8') as f:
                writer = csv.writer(f)
                writer.writerow([
                    datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    'O' if face_detected else 'X',
                    'O' if self.eyes_detected else 'X',
                    'O' if self.body_detected else 'X',
                    status,
                    f"{self.focus_score:.1f}",
                    f"{self.posture_score:.1f}"
                ])
            self.last_save = time.time()
        
        return frame
    
    def generate_frames(self):
        """비디오 스트림 생성"""
        while True:
            ret, frame = self.camera.read()
            if not ret:
                continue
            frame = self.process_frame(frame)
            _, buffer = cv2.imencode('.jpg', frame)
            frame = buffer.tobytes()
            yield (b'--frame\r\nContent-Type: image/jpeg\r\n\r\n' + frame + b'\r\n')
    
    def get_stats(self):
        """현재 통계 반환"""
        focus_rate = (self.focus_frames / self.frame_count * 100) if self.frame_count > 0 else 0
        elapsed = (datetime.now() - self.start_time).total_seconds()
        
        # 상태 판단
        if self.use_eye_detection and not self.eyes_detected and self.no_face_frames < AWAY_THRESHOLD:
            current_status = "졸음"
        elif self.no_face_frames < AWAY_THRESHOLD:
            current_status = "집중"
        elif self.use_body_detection and self.body_detected and self.no_face_frames < AWAY_THRESHOLD * 2:
            current_status = "자세불량"
        else:
            current_status = "이탈"
        
        return {
            "score": round(self.focus_score, 1),
            "posture_score": round(self.posture_score, 1),
            "focus_rate": round(focus_rate, 1),
            "status": current_status,
            "elapsed_minutes": int(elapsed // 60),
            "elapsed_seconds": int(elapsed % 60),
            "score_history": list(self.score_history),
            "posture_history": list(self.posture_history),
            "interruptions": self.interruption_count,
            "eyes_detected": self.eyes_detected,
            "body_detected": self.body_detected
        }
    
    def cleanup(self):
        """시스템 종료"""
        if self.camera:
            self.camera.release()
        if self.gpio_ok and gpio_available:
            try:
                GPIO.output(LED_PIN, GPIO.LOW)
                GPIO.cleanup()
            except:
                pass
        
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
        
        stats = {
            'session_id': self.session_id,
            'start_time': self.start_time.strftime("%Y-%m-%d %H:%M:%S"),
            'end_time': end_time.strftime("%Y-%m-%d %H:%M:%S"),
            'total_duration_minutes': round(total_duration / 60, 1),
            'frames_processed': self.frame_count,
            'focus_rate': round(focus_rate, 1),
            'final_score': round(self.focus_score, 1),
            'posture_score': round(self.posture_score, 1),
            'interruptions': self.interruption_count,
            'focus_sessions': self.focus_sessions
        }
        
        with open(self.json_file, 'w', encoding='utf-8') as f:
            json.dump(stats, f, indent=2, ensure_ascii=False)
        
        print("\n" + "=" * 60)
        print("세션 통계")
        print("=" * 60)
        print(f"총 시간: {stats['total_duration_minutes']}분")
        print(f"집중률: {stats['focus_rate']}%")
        print(f"최종 점수: {stats['final_score']}/100")
        print(f"자세 점수: {stats['posture_score']}/100")
        print(f"중단 횟수: {stats['interruptions']}회")
        print(f"\n파일: {self.csv_file}, {self.json_file}")
        print("=" * 60)


# Flask 웹 서버
app = Flask(__name__)
monitor = FocusMonitor()

@app.route('/')
def index():
    return '''
    <!DOCTYPE html>
    <html lang="ko">
    <head>
        <meta charset="utf-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>AI 집중력 모니터링 시스템</title>
        <script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
        <style>
            * { margin: 0; padding: 0; box-sizing: border-box; }
            body {
                background: #0a0a0a;
                color: #ffffff;
                font-family: -apple-system, BlinkMacSystemFont, "Malgun Gothic", sans-serif;
                padding: 20px;
            }
            .container { max-width: 1400px; margin: 0 auto; }
            header {
                background: linear-gradient(135deg, #1a1a1a 0%, #2a2a2a 100%);
                padding: 30px;
                border-radius: 12px;
                margin-bottom: 20px;
                border: 1px solid #333;
            }
            h1 {
                font-size: 28px;
                font-weight: 700;
                margin-bottom: 5px;
                background: linear-gradient(90deg, #fff 0%, #aaa 100%);
                -webkit-background-clip: text;
                -webkit-text-fill-color: transparent;
            }
            .subtitle { font-size: 14px; color: #888; }
            .main-content {
                display: grid;
                grid-template-columns: 1fr 1fr;
                gap: 20px;
                margin-bottom: 20px;
            }
            .video-section {
                background: #1a1a1a;
                border-radius: 12px;
                overflow: hidden;
                border: 1px solid #333;
            }
            .video-section img { width: 100%; height: auto; display: block; }
            .stats-section {
                background: #1a1a1a;
                padding: 20px;
                border-radius: 12px;
                border: 1px solid #333;
            }
            .stats-grid {
                display: grid;
                grid-template-columns: repeat(3, 1fr);
                gap: 15px;
                margin-bottom: 20px;
            }
            .stat-card {
                background: #0a0a0a;
                padding: 20px;
                border-radius: 8px;
                border: 2px solid #333;
                transition: all 0.3s;
            }
            .stat-card.active {
                border-color: #fff;
                box-shadow: 0 0 20px rgba(255, 255, 255, 0.1);
            }
            .stat-label {
                font-size: 12px;
                color: #888;
                text-transform: uppercase;
                letter-spacing: 1px;
                margin-bottom: 10px;
            }
            .stat-value {
                font-size: 42px;
                font-weight: 700;
                color: #fff;
            }
            .stat-card.focused .stat-value { color: #4caf50; }
            .stat-card.away .stat-value { color: #f44336; }
            .stat-card.drowsy .stat-value { color: #ff9800; }
            .stat-card.posture .stat-value { color: #ffeb3b; }
            .chart-container {
                background: #0a0a0a;
                padding: 20px;
                border-radius: 8px;
                border: 2px solid #333;
                height: 300px;
            }
            .indicator {
                display: inline-block;
                width: 10px;
                height: 10px;
                border-radius: 50%;
                margin-right: 8px;
                animation: pulse 2s infinite;
            }
            .indicator.active { background: #4caf50; }
            .indicator.inactive { background: #666; }
            @keyframes pulse {
                0%, 100% { opacity: 1; }
                50% { opacity: 0.5; }
            }
            footer {
                text-align: center;
                margin-top: 30px;
                font-size: 12px;
                color: #666;
                padding: 20px;
                border-top: 1px solid #333;
            }
        </style>
    </head>
    <body>
        <div class="container">
            <header>
                <h1>AI 집중력 모니터링 시스템</h1>
                <p class="subtitle">얼굴·눈·상반신 인식 기반 실시간 집중도 및 자세 분석</p>
            </header>
            
            <div class="main-content">
                <div class="video-section">
                    <img src="/video_feed" alt="실시간 영상">
                </div>
                
                <div class="stats-section">
                    <div class="stats-grid">
                        <div class="stat-card" id="status-card">
                            <div class="stat-label">
                                <span class="indicator" id="indicator"></span>현재 상태
                            </div>
                            <div class="stat-value" id="status">-</div>
                        </div>
                        <div class="stat-card">
                            <div class="stat-label">집중 점수</div>
                            <div class="stat-value" id="score">-</div>
                        </div>
                        <div class="stat-card">
                            <div class="stat-label">자세 점수</div>
                            <div class="stat-value" id="posture">-</div>
                        </div>
                        <div class="stat-card">
                            <div class="stat-label">집중률</div>
                            <div class="stat-value" id="focus">-</div>
                        </div>
                        <div class="stat-card">
                            <div class="stat-label">경과 시간</div>
                            <div class="stat-value" id="time" style="font-size: 28px;">-</div>
                        </div>
                        <div class="stat-card" id="detection-card">
                            <div class="stat-label">감지 상태</div>
                            <div style="font-size: 14px; line-height: 1.8; color: #aaa;">
                                <div id="face-detect">얼굴: -</div>
                                <div id="eye-detect">눈: -</div>
                                <div id="body-detect">상반신: -</div>
                            </div>
                        </div>
                    </div>
                    
                    <div class="chart-container">
                        <canvas id="scoreChart"></canvas>
                    </div>
                </div>
            </div>
            
            <footer>
                AI-Powered Focus & Posture Monitoring System
            </footer>
        </div>

        <script>
            const ctx = document.getElementById('scoreChart').getContext('2d');
            const scoreChart = new Chart(ctx, {
                type: 'line',
                data: {
                    labels: [],
                    datasets: [{
                        label: '집중 점수',
                        data: [],
                        borderColor: '#4caf50',
                        backgroundColor: 'rgba(76, 175, 80, 0.1)',
                        borderWidth: 2,
                        tension: 0.4,
                        fill: true
                    }, {
                        label: '자세 점수',
                        data: [],
                        borderColor: '#2196f3',
                        backgroundColor: 'rgba(33, 150, 243, 0.1)',
                        borderWidth: 2,
                        tension: 0.4,
                        fill: true
                    }]
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    plugins: {
                        legend: { labels: { color: '#fff' } }
                    },
                    scales: {
                        y: {
                            beginAtZero: true,
                            max: 100,
                            ticks: { color: '#888' },
                            grid: { color: '#333' }
                        },
                        x: {
                            ticks: { color: '#888' },
                            grid: { color: '#333' }
                        }
                    }
                }
            });

            async function updateStats() {
                try {
                    const response = await fetch('/stats');
                    const data = await response.json();
                    
                    const statusCard = document.getElementById('status-card');
                    const statusEl = document.getElementById('status');
                    const indicator = document.getElementById('indicator');
                    
                    statusEl.textContent = data.status;
                    statusCard.className = 'stat-card active';
                    
                    if (data.status === '집중') {
                        statusCard.classList.add('focused');
                        indicator.className = 'indicator active';
                    } else if (data.status === '이탈') {
                        statusCard.classList.add('away');
                        indicator.className = 'indicator inactive';
                    } else if (data.status === '졸음') {
                        statusCard.classList.add('drowsy');
                        indicator.className = 'indicator inactive';
                    } else if (data.status === '자세불량') {
                        statusCard.classList.add('posture');
                        indicator.className = 'indicator inactive';
                    }
                    
                    document.getElementById('score').textContent = data.score;
                    document.getElementById('posture').textContent = data.posture_score;
                    document.getElementById('focus').textContent = data.focus_rate + '%';
                    document.getElementById('time').textContent = 
                        data.elapsed_minutes + ':' + String(data.elapsed_seconds).padStart(2, '0');
                    
                    document.getElementById('face-detect').innerHTML = 
                        '얼굴: ' + (data.eyes_detected ? '<span style="color: #4caf50;">✓</span>' : '<span style="color: #f44336;">✗</span>');
                    document.getElementById('eye-detect').innerHTML = 
                        '눈: ' + (data.eyes_detected ? '<span style="color: #4caf50;">✓</span>' : '<span style="color: #f44336;">✗</span>');
                    document.getElementById('body-detect').innerHTML = 
                        '상반신: ' + (data.body_detected ? '<span style="color: #4caf50;">✓</span>' : '<span style="color: #f44336;">✗</span>');
                    
                    if (data.score_history && data.score_history.length > 0) {
                        scoreChart.data.labels = data.score_history.map((_, i) => i + 's');
                        scoreChart.data.datasets[0].data = data.score_history;
                        scoreChart.data.datasets[1].data = data.posture_history || [];
                        scoreChart.update('none');
                    }
                } catch (error) {
                    console.error('통계 업데이트 실패:', error);
                }
            }
            
            setInterval(updateStats, 1000);
            updateStats();
        </script>
    </body>
    </html>
    '''

@app.route('/video_feed')
def video_feed():
    return Response(monitor.generate_frames(), 
                    mimetype='multipart/x-mixed-replace; boundary=frame')

@app.route('/stats')
def stats():
    return jsonify(monitor.get_stats())

def get_local_ip():
    """로컬 IP 주소 가져오기"""
    import socket
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except:
        return "127.0.0.1"

if __name__ == '__main__':
    try:
        local_ip = get_local_ip()
        print("[INFO] Flask 서버 시작 중...")
        print("[INFO] 로컬 접속: http://localhost:5000")
        print(f"[INFO] 모바일 접속: http://{local_ip}:5000")
        print("[INFO] 종료: Ctrl+C\n")
        app.run(host='0.0.0.0', port=5000, debug=False)
    except KeyboardInterrupt:
        print("\n[INFO] 시스템 종료 중...")
    finally:
        monitor.cleanup()