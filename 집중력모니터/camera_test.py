import cv2
import sys

print()
print("=" *60)#
print("Camera test - Week 1 Day 2")
print("=" * 60)
print()

print("Starting camera...")
camera= cv2.VideoCapture(0)

if not camera.isOpened():
	print("ERROP: Cannot find Camera")
	print()
	print("Solutions:")
	print("1. Chech if webcam is plugged in")
	sys.exit()
print("Camera connected")
print()

camera.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
camera.set(cv2.CAP_PROP_FRAME_HEIGHT, 400)

print("Instructions:")
print(" New widon will open")
print(" You will see your face")
print(" Press 'q' to quit")
print(" Press 's' to save screenshot")

import time
time.sleep(3)

frame_count =0
screenshot_count = 0

print()
print("Camera is running...")

while Ture:
	ret, photo = camera.read()

	if not ret:
		print("Failed to capture frame, retrying...")
		continue

	frame_count += 1

	cv2.putText(photo, f'Frame: {frame_count}',(10,30),
		cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)

	cv2.putText(photo, f'Screenshorts: 

