import cv2
import numpy as np

from app.camera.frames import BGRFrame
from app.detection.contracts import Detection
from app.detection.zone import Zone


def annotate(
    frame: BGRFrame,
    zone: Zone,
    detections: tuple[Detection, ...],
    *,
    incident: bool,
) -> BGRFrame:
    image = frame.copy()
    height, width = image.shape[:2]
    vertices = np.rint(zone.contour(width, height)).astype(np.int32)
    cv2.polylines(image, [vertices], True, (255, 210, 30), 2, cv2.LINE_AA)

    for detection in detections:
        if detection.class_name == "person":
            inside = zone.contains(detection.foot, width, height)
            color = (0, 110, 255) if inside else (0, 210, 60)
            foot_x, foot_y = (round(value) for value in detection.foot)
            cv2.circle(image, (min(foot_x, width - 1), min(foot_y, height - 1)), 4, color, -1)
        else:
            color = (210, 165, 90)
        x1, y1 = round(detection.x1), round(detection.y1)
        x2, y2 = min(round(detection.x2), width - 1), min(round(detection.y2), height - 1)
        cv2.rectangle(image, (x1, y1), (x2, y2), color, 2)
        cv2.putText(
            image, f"{detection.class_name} {detection.confidence:.2f}", (x1, max(14, y1 - 5)),
            cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 2, cv2.LINE_AA,
        )
    if incident:
        cv2.putText(image, "ZONE VIOLATION", (10, 26), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 110, 255), 2)
    return image
