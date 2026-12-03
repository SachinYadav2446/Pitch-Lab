import cv2
import numpy as np
import sys
sys.path.append('../')
from utils import measure_distance, measure_xy_distance, read_stub, save_stub


class CameraMovementEstimator:
    def __init__(self, frame):
        self.minimum_distance = 5

        self.lk_params = dict(
            winSize=(15, 15),
            maxLevel=2,
            criteria=(cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 10, 0.03)
        )

        first_frame_grayscale = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        h, w = first_frame_grayscale.shape
        mask_features = np.zeros_like(first_frame_grayscale)
        mask_features[:, 0:max(20, int(w * 0.03))] = 1
        mask_features[:, int(w * 0.85):w] = 1

        self.features = dict(
            maxCorners=100,
            qualityLevel=0.3,
            minDistance=3,
            blockSize=7,
            mask=mask_features
        )

    def add_adjust_positions_to_tracks(self, tracks, camera_movement_per_frame):
        for object_name, object_tracks in tracks.items():
            for frame_num, track in enumerate(object_tracks):
                camera_movement = camera_movement_per_frame[frame_num] if frame_num < len(camera_movement_per_frame) else [0, 0]
                for track_id, track_info in track.items():
                    position = track_info['position']
                    position_adjusted = (position[0] - camera_movement[0], position[1] - camera_movement[1])
                    tracks[object_name][frame_num][track_id]['position_adjusted'] = position_adjusted

    def get_camera_movement(self, frames, read_from_stub=False, stub_path=None):
        if read_from_stub and stub_path:
            camera_movement = read_stub(stub_path, frames)
            if camera_movement is not None:
                return camera_movement

        camera_movement = [[0, 0] for _ in range(len(frames))]
        if len(frames) == 0:
            return camera_movement

        old_gray = cv2.cvtColor(frames[0], cv2.COLOR_BGR2GRAY)
        old_features = cv2.goodFeaturesToTrack(old_gray, **self.features)

        for frame_num in range(1, len(frames)):
            frame_gray = cv2.cvtColor(frames[frame_num], cv2.COLOR_BGR2GRAY)
            if old_features is None or len(old_features) == 0:
                old_features = cv2.goodFeaturesToTrack(old_gray, **self.features)
                if old_features is None or len(old_features) == 0:
                    old_gray = frame_gray.copy()
                    continue

            new_features, _, _ = cv2.calcOpticalFlowPyrLK(old_gray, frame_gray, old_features, None, **self.lk_params)

            dxs, dys, dists = [], [], []

            if new_features is not None:
                for new, old in zip(new_features, old_features):
                    new_features_point = new.ravel()
                    old_features_point = old.ravel()

                    distance = measure_distance(new_features_point, old_features_point)
                    dx, dy = measure_xy_distance(old_features_point, new_features_point)
                    if distance < 45.0:
                        dists.append(distance)
                        dxs.append(dx)
                        dys.append(dy)

            if dists:
                med_dist = float(np.median(dists))
                if med_dist > self.minimum_distance:
                    camera_movement[frame_num] = [float(np.median(dxs)), float(np.median(dys))]
                    old_features = cv2.goodFeaturesToTrack(frame_gray, **self.features)

            old_gray = frame_gray.copy()

        if stub_path:
            save_stub(stub_path, frames, camera_movement)

        return camera_movement

    def draw_camera_movement(self, frames, camera_movement_per_frame):
        for frame_num, frame in enumerate(frames):
            frame = frame.copy()

            overlay = frame.copy()
            cv2.rectangle(overlay, (0, 0), (500, 100), (255, 255, 255), -1)
            alpha = 0.6
            cv2.addWeighted(overlay, alpha, frame, 1 - alpha, 0, frame)

            x_movement, y_movement = camera_movement_per_frame[frame_num]
            frame = cv2.putText(frame, f"Camera Movement X: {x_movement:.2f}", (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 0, 0), 3)
            frame = cv2.putText(frame, f"Camera Movement Y: {y_movement:.2f}", (10, 60), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 0, 0), 3)

            yield frame
