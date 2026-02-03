import cv2

face_finder = cv2.CascadeClassifier(
	'haarcascade_frontalface_default.xml'
)

camera = cv2.VideoCapture(0)

print("Press 'q' to quit")

while True:
	ret, photo = camera.read()

	gray = cv2.cvtColor(photo, cv2.COLOR_BGR2GRAY)

	faces = face_finder.detectMultiScale(gray, 1.3, 5)

	for(x, y, w, h) in faces:
		cv2.rectangle(photo, (x,y), (x+w, y+h), (0, 255, 0),2)
		cv2.putText(photo, 'Face Found!', (x,y-10),
			cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0,255,0),2)

	cv2.imshow('Face Detection', photo)

	if cv2.waitKey(1) == ord('q'):
		break

camera.release()
cv2.destroyAllWindows()
