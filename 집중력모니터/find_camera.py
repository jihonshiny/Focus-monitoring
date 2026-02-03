import cv2

print("카메라 찾는 중...")
print()

for i in range(10):
    camera = cv2.VideoCapture(i)
    if camera.isOpened():
        ret, frame = camera.read()
        if ret:
            print(f"✅ 카메라 발견: /dev/video{i}")
            print(f"   해상도: {int(camera.get(3))}x{int(camera.get(4))}")
        camera.release()
    else:
        print(f"❌ /dev/video{i} - 없음")

print()
print("완료!")