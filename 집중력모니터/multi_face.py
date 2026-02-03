import cv2

print("Loading face detector...")


face_finder = cv2.CascadeClassifier('haarcascade_frontalface_default.xml')

if face_finder.empty():
	print("ERROR: Cannot load!")
	exit()

print(" Loaded!")
print(" Instructions: ")
print(" - Show multiple faces to camera")
print(" - Each face gets a number")
print(" - Diffrent colors for each person")
print(" - Press 'q' ro quit")

camera = cv2.VideoCapture(0)

frame_count = 0
max_faces_found = 0

print("Starting in 3 seconds...")
import time
time.sleep(3)

while True:
	ret, photo = camera.read()

	if not ret:
		countinue

	frame_count += 1

	gray = cv2.cvtColor(photo, cv2.COLOR_BGR2GRAY)

	faces = face_finder.detectMultiScale(gray, 1.3, 5)

	num_faces = len(faces)

	if num_faces > max_faces_found:
		max_faces_found = num_faces

	for i, (x,y,w,h) in enumerate(faces, 1):

		if i == 1:
			color = (0,255,0)
			name = "Person £1"
		elif i == 2:
			color = (255, 0, 0)
			name = "Person £2"
		elif i == 3:
			color = (0, 0, 255)
			name = "Person £3"
		else:
			color = (255, 255, 0)
			name = f"Person £{i}"

		cv2.rectangle(photo, (x,y), (x+w, y+h), color, 2)

		cv2.putText(photo, name, (x, y-10),cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 2)

	cv2.putText(photo, f'Faces: {num_faces}', (10,30),
		cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 255, 255), 2)

	cv2.putText(photo, f'Max: {max_faces_found}', (10, 70),
		cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2)

	cv2.putText(photo, f'Frame: {frame_count}', (10, 110),
		cv2.FONT_HERSHEY_SIMPLEX, 0.6, (200, 200, 200), 2)

	cv2.putText(photo, "Press 'q' to quit", (10, 450),
		cv2. FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)

	cv2.imshow('Multi-Face Detection', photo)

	if cv2.waitKey(1) == ord('q'):
		break

camera.release()
cv2.destroyAllWindows()


print()
print("=" * 60)
print(f"Total frames: {frame_count}")
print(f"Max faces detected: {max_faces_found}")
print("Multi-face detection complete!")
print("=" * 60)

