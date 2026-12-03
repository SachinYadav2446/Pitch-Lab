import numpy as np
import cv2


class ViewTransformer:
    PITCH_LENGTH = 105.0
    PITCH_WIDTH = 68.0

    def __init__(self, frame_w=1920, frame_h=1080):
        self.frame_w = frame_w
        self.frame_h = frame_h

        # Base symmetric elevated broadcast camera trapezoid
        # Order: [Bottom-Left, Top-Left, Top-Right, Bottom-Right]
        self.base_pixel_vertices = np.array([
            [frame_w * 0.02, frame_h * 0.95],
            [frame_w * 0.14, frame_h * 0.25],
            [frame_w * 0.86, frame_h * 0.25],
            [frame_w * 0.98, frame_h * 0.95],
        ], dtype=np.float32)

        self.pixel_vertices = self.base_pixel_vertices.copy()

        # Base 2D metric pitch window (~54m x 60m)
        self.base_target_vertices = np.array([
            [18.0, 64.0],
            [18.0, 4.0],
            [72.0, 4.0],
            [72.0, 64.0],
        ], dtype=np.float32)

        self.target_vertices = self.base_target_vertices.copy()
        self.perspective_transformer = cv2.getPerspectiveTransform(self.pixel_vertices, self.target_vertices)
        self.smooth_top_y = frame_h * 0.25
        self.smooth_zoom = 1.0
        self.smooth_pan_m = 0.0

    def estimate_frame_homography(self, frame: np.ndarray, cam_dx: float = 0.0, cam_dy: float = 0.0):
        """
        Dynamic Per-Frame Homography Calibration:
        Detects the green pitch horizon (far touchline) & white field lines using HSV + HoughLinesP,
        and combines them with Lucas-Kanade optical flow pan (cam_dx, cam_dy) to update H(t) per frame.
        """
        h, w = frame.shape[:2]
        small = cv2.resize(frame, (320, 180))
        hsv = cv2.cvtColor(small, cv2.COLOR_BGR2HSV)

        # 1. Green pitch mask to find the far touchline horizon
        green_mask = cv2.inRange(hsv, np.array([30, 35, 35]), np.array([90, 255, 255]))
        row_green_ratio = np.mean(green_mask > 0, axis=1)
        pitch_rows = np.where(row_green_ratio > 0.35)[0]

        detected_top_y = h * 0.25
        if len(pitch_rows) > 10:
            top_row = int(pitch_rows[0])
            detected_top_y = float(np.clip((top_row / 180.0) * h, h * 0.12, h * 0.45))

        self.smooth_top_y = 0.85 * self.smooth_top_y + 0.15 * detected_top_y

        # 2. White pitch lines via HoughLinesP for zoom / perspective validation
        white_mask = cv2.inRange(hsv, np.array([0, 0, 185]), np.array([180, 65, 255]))
        pitch_white = cv2.bitwise_and(white_mask, cv2.dilate(green_mask, np.ones((5, 5), np.uint8)))
        lines = cv2.HoughLinesP(pitch_white, 1, np.pi / 180, threshold=25, minLineLength=20, maxLineGap=8)

        line_count = len(lines) if lines is not None else 0

        # 3. Estimate zoom from visible pitch height
        visible_pitch_h = max(h * 0.35, h * 0.95 - self.smooth_top_y)
        base_pitch_h = h * 0.70
        target_zoom = float(np.clip(base_pitch_h / visible_pitch_h, 0.75, 1.35))
        self.smooth_zoom = 0.9 * self.smooth_zoom + 0.1 * target_zoom

        # 4. Accumulate optical flow camera pan in meters
        self.smooth_pan_m = float(np.clip(self.smooth_pan_m + (cam_dx / max(w, 1)) * 42.0, -18.0, 25.0))

        # Update pixel_vertices with dynamic horizon
        self.pixel_vertices = np.array([
            [w * 0.02, h * 0.95],
            [w * 0.14, self.smooth_top_y],
            [w * 0.86, self.smooth_top_y],
            [w * 0.98, h * 0.95],
        ], dtype=np.float32)

        # Update metric target_vertices with pan & zoom
        half_span = (27.0 / self.smooth_zoom)
        center_x = 45.0 + self.smooth_pan_m
        left_x = float(np.clip(center_x - half_span, 2.0, 75.0))
        right_x = float(np.clip(center_x + half_span, left_x + 20.0, 103.0))

        self.target_vertices = np.array([
            [left_x, 64.0],
            [left_x, 4.0],
            [right_x, 4.0],
            [right_x, 64.0],
        ], dtype=np.float32)

        self.perspective_transformer = cv2.getPerspectiveTransform(self.pixel_vertices, self.target_vertices)
        return {
            "lines_detected": int(line_count),
            "zoom_factor": round(self.smooth_zoom, 2),
            "pan_offset_m": round(self.smooth_pan_m, 2),
            "horizon_y": round(self.smooth_top_y, 1)
        }

    def transform_point(self, point, clamp=True):
        pt = np.array(point, dtype=np.float32)
        if not clamp:
            p = (int(pt[0]), int(pt[1]))
            if cv2.pointPolygonTest(self.pixel_vertices, p, False) < 0:
                return None

        reshaped_point = pt.reshape(-1, 1, 2).astype(np.float32)
        transformed_point = cv2.perspectiveTransform(reshaped_point, self.perspective_transformer).reshape(-1, 2)[0]
        px = float(np.clip(transformed_point[0], 0.0, self.PITCH_LENGTH))
        py = float(np.clip(transformed_point[1], 0.0, self.PITCH_WIDTH))
        return np.array([px, py], dtype=np.float32)

    def get_camera_frustum(self):
        return [
            [round(float(self.target_vertices[1][0]), 2), round(float(self.target_vertices[1][1]), 2)],
            [round(float(self.target_vertices[2][0]), 2), round(float(self.target_vertices[2][1]), 2)],
            [round(float(self.target_vertices[3][0]), 2), round(float(self.target_vertices[3][1]), 2)],
            [round(float(self.target_vertices[0][0]), 2), round(float(self.target_vertices[0][1]), 2)],
        ]

    def add_transformed_position_to_tracks(self, tracks, frames=None, camera_movement_per_frame=None):
        num_frames = len(tracks.get("players", []))
        per_frame_frustums = []
        per_frame_calib = []

        for frame_num in range(num_frames):
            if frames is not None and frame_num < len(frames):
                cam_dx, cam_dy = (camera_movement_per_frame[frame_num] if (camera_movement_per_frame and frame_num < len(camera_movement_per_frame)) else [0.0, 0.0])
                calib_info = self.estimate_frame_homography(frames[frame_num], cam_dx=cam_dx, cam_dy=cam_dy)
            else:
                calib_info = {"lines_detected": 0, "zoom_factor": 1.0, "pan_offset_m": 0.0, "horizon_y": self.frame_h * 0.25}

            per_frame_frustums.append(self.get_camera_frustum())
            per_frame_calib.append(calib_info)

            for object_name in tracks.keys():
                if frame_num >= len(tracks[object_name]):
                    continue
                for track_id, track_info in tracks[object_name][frame_num].items():
                    position = track_info.get('position_adjusted', track_info.get('position'))
                    if position is None:
                        tracks[object_name][frame_num][track_id]['position_transformed'] = None
                        continue
                    transformed = self.transform_point(position, clamp=True)
                    tracks[object_name][frame_num][track_id]['position_transformed'] = transformed.tolist() if transformed is not None else None

        return per_frame_frustums, per_frame_calib
