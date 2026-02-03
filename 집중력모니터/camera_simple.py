import cv2

camera = cv2.VideoCapture(0)

while True:
	ret, photo = camera.read()
	cv2.imshow('My Face',photo)

	if cv2.waitKey(1) == ord('q'):
		break

camera.release()
cv2.destroyAllWindows()


