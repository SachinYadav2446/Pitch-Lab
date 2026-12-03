import numpy as np
import cv2


class ViewTransformer:
    PITCH_LENGTH = 105.0
    PITCH_WIDTH = 68.0

    def __init__(self, frame_w=1920, frame_h=1080):
        self.frame_w = frame_w
        self.frame_h = frame_h

        self.pixel_vertices = np.array([
            [frame_w * 0.02, frame_h * 0.95],
            [frame_w * 0.14, frame_h * 0.25],
            [frame_w * 0.86, frame_h * 0.25],
            [frame_w * 0.98, frame_h * 0.95],
        ], dtype=np.float32)

        # Local camera-frame metric window (~54m x 60m) used for speed/distance calculation
        self.target_vertices = np.array([
            [0.0, 64.0],
            [0.0, 4.0],
            [54.0, 4.0],
            [54.0, 64.0],
        ], dtype=np.float32)

        self.perspective_transformer = cv2.getPerspectiveTransform(self.pixel_vertices, self.target_vertices)
        self.smooth_top_y = frame_h * 0.25
        self.smooth_bottom_y = frame_h * 0.94
        self.smooth_angle = 0.0
        self._angle_init = False
        self.smooth_zoom = 1.0
        self.base_left_x = 14.0
        self.smooth_pan_m = 0.0

    def estimate_initial_zone(self, first_frame: np.ndarray):
        """
        Checks whether the left or right goal endline is visible in the opening frame
        so the initial CAMERA FOV aligns with the actual pitch zone (Left Box / Midfield / Right Box).
        """
        small = cv2.resize(first_frame, (320, 180))
        hsv = cv2.cvtColor(small, cv2.COLOR_BGR2HSV)
        green_mask = cv2.inRange(hsv, np.array([30, 35, 35]), np.array([90, 255, 255]))

        # Compare pitch density on far-left vs far-right mid-band
        left_green = float(np.mean(green_mask[45:150, 0:60] > 0))
        right_green = float(np.mean(green_mask[45:150, 260:320] > 0))

        if left_green < right_green - 0.12:
            # Left endline / goal area is visible
            self.base_left_x = 0.0
            self.base_span_x = 38.0
        elif right_green < left_green - 0.12:
            # Right endline / goal area is visible
            self.base_left_x = 67.0
            self.base_span_x = 38.0
        else:
            # Midfield wide tactical camera (covers center circle toward penalty box)
            self.base_left_x = 30.0
            self.base_span_x = 50.0

    def estimate_frame_homography(self, frame: np.ndarray, cam_dx: float = 0.0, cam_dy: float = 0.0):
        """
        Dynamic Per-Frame Homography Calibration:
        Detects the green pitch horizon & white field lines via HoughLinesP.
        Keeps local metric coordinates camera-stabilized for accurate speed calculation,
        while accumulating optical-flow pan separately for the global 2D radar & CAMERA FOV.
        """
        h, w = frame.shape[:2]
        small = cv2.resize(frame, (320, 180))
        hsv = cv2.cvtColor(small, cv2.COLOR_BGR2HSV)

        green_mask = cv2.inRange(hsv, np.array([30, 35, 35]), np.array([90, 255, 255]))
        row_green_ratio = np.mean(green_mask > 0, axis=1)
        pitch_rows = np.where(row_green_ratio > 0.55)[0]

        detected_top_y = h * 0.28
        detected_bottom_y = h * 0.94
        if len(pitch_rows) > 10:
            top_row = int(pitch_rows[0])
            bottom_row = int(pitch_rows[-1])
            detected_top_y = float(np.clip((top_row / 180.0) * h, h * 0.15, h * 0.45))
            detected_bottom_y = float(np.clip((bottom_row / 180.0) * h, h * 0.72, h * 0.98))

        self.smooth_top_y = 0.85 * self.smooth_top_y + 0.15 * detected_top_y
        self.smooth_bottom_y = 0.85 * self.smooth_bottom_y + 0.15 * detected_bottom_y

        white_mask = cv2.inRange(hsv, np.array([0, 0, 185]), np.array([180, 65, 255]))
        pitch_white = cv2.bitwise_and(white_mask, cv2.dilate(green_mask, np.ones((5, 5), np.uint8)))
        lines = cv2.HoughLinesP(pitch_white, 1, np.pi / 180, threshold=25, minLineLength=20, maxLineGap=8)
        line_count = len(lines) if lines is not None else 0

        horiz_angles = []
        if lines is not None:
            for l in lines:
                lx1, ly1, lx2, ly2 = l.ravel()[:4]
                ang = float(np.degrees(np.arctan2(ly2 - ly1, lx2 - lx1)))
                if ang < -90:
                    ang += 180
                if ang > 90:
                    ang -= 180
                if -28.0 <= ang <= 28.0:
                    horiz_angles.append(ang)

        if horiz_angles:
            med_ang = float(np.median(horiz_angles))
            if not self._angle_init:
                self.smooth_angle = med_ang
                self._angle_init = True
            else:
                self.smooth_angle = 0.85 * self.smooth_angle + 0.15 * med_ang

        visible_pitch_h = max(h * 0.32, self.smooth_bottom_y - self.smooth_top_y)
        base_pitch_h = h * 0.65
        target_zoom = float(np.clip(base_pitch_h / visible_pitch_h, 0.80, 1.25))
        self.smooth_zoom = 0.9 * self.smooth_zoom + 0.1 * target_zoom

        # Accumulate optical-flow pan in meters for radar/FOV display only
        self.smooth_pan_m = float(np.clip(self.smooth_pan_m + (cam_dx / max(w, 1)) * 18.0, -10.0, 10.0))

        # Automatic diagonal perspective skew compensation from pitch line angle
        # When camera angles toward a corner (e.g. -12 deg), shift Top-Left right so goal line aligns with X=0
        skew_norm = float(np.clip(-self.smooth_angle / 14.0, -1.0, 1.0))
        tl_x = w * np.clip(0.18 + skew_norm * 0.22, 0.08, 0.42)
        tr_x = w * np.clip(0.82 + skew_norm * 0.12, 0.65, 0.96)
        bl_y = float(np.clip(self.smooth_bottom_y - max(0.0, skew_norm) * h * 0.18, h * 0.65, h * 0.98))
        br_y = float(np.clip(self.smooth_bottom_y - max(0.0, -skew_norm) * h * 0.18, h * 0.65, h * 0.98))
        tl_y = float(np.clip(self.smooth_top_y + max(0.0, skew_norm) * h * 0.05, h * 0.15, h * 0.48))
        tr_y = float(np.clip(self.smooth_top_y + max(0.0, -skew_norm) * h * 0.05, h * 0.15, h * 0.48))

        self.pixel_vertices = np.array([
            [0.0, bl_y],
            [tl_x, tl_y],
            [tr_x, tr_y],
            [float(w), br_y],
        ], dtype=np.float32)

        span_x = getattr(self, "base_span_x", 42.0) / self.smooth_zoom
        self.target_vertices = np.array([
            [0.0, 64.0],
            [0.0, 4.0],
            [span_x, 4.0],
            [span_x, 64.0],
        ], dtype=np.float32)

        self.perspective_transformer = cv2.getPerspectiveTransform(self.pixel_vertices, self.target_vertices)
        return {
            "lines_detected": int(line_count),
            "zoom_factor": round(self.smooth_zoom, 2),
            "pan_offset_m": round(self.smooth_pan_m, 2),
            "horizon_y": round(self.smooth_top_y, 1),
            "span_x": round(span_x, 2)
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

    def get_camera_frustum(self, span_x=54.0, pan_m=0.0):
        left_x = float(np.clip(self.base_left_x + pan_m, 0.0, self.PITCH_LENGTH - 25.0))
        right_x = float(np.clip(left_x + span_x, left_x + 20.0, self.PITCH_LENGTH))
        return [
            [round(left_x, 2), 4.0],
            [round(right_x, 2), 4.0],
            [round(right_x, 2), 64.0],
            [round(left_x, 2), 64.0],
        ]

    def add_transformed_position_to_tracks(self, tracks, frames=None, camera_movement_per_frame=None):
        num_frames = len(tracks.get("players", []))
        per_frame_frustums = []
        per_frame_calib = []

        if frames is not None and len(frames) > 0:
            self.estimate_initial_zone(frames[0])

        for frame_num in range(num_frames):
            if frames is not None and frame_num < len(frames):
                cam_dx, cam_dy = (camera_movement_per_frame[frame_num] if (camera_movement_per_frame and frame_num < len(camera_movement_per_frame)) else [0.0, 0.0])
                calib_info = self.estimate_frame_homography(frames[frame_num], cam_dx=cam_dx, cam_dy=cam_dy)
            else:
                calib_info = {"lines_detected": 0, "zoom_factor": 1.0, "pan_offset_m": 0.0, "horizon_y": self.frame_h * 0.25, "span_x": 54.0}

            frustum = self.get_camera_frustum(span_x=calib_info["span_x"], pan_m=calib_info["pan_offset_m"])
            per_frame_frustums.append(frustum)
            per_frame_calib.append(calib_info)

            for object_name in tracks.keys():
                if frame_num >= len(tracks[object_name]):
                    continue
                for track_id, track_info in tracks[object_name][frame_num].items():
                    # Use camera-stabilized position_adjusted for SpeedAndDistance_Estimator
                    position = track_info.get('position_adjusted', track_info.get('position'))
                    if position is None:
                        tracks[object_name][frame_num][track_id]['position_transformed'] = None
                        continue
                    local_pt = self.transform_point(position, clamp=True)
                    if local_pt is None:
                        tracks[object_name][frame_num][track_id]['position_transformed'] = None
                        continue

                    tracks[object_name][frame_num][track_id]['position_transformed'] = local_pt.tolist()
                    # Clamp global radar position strictly inside the active CAMERA FOV frustum
                    global_x = float(np.clip(frustum[0][0] + local_pt[0], frustum[0][0], frustum[1][0]))
                    global_y = float(np.clip(local_pt[1], frustum[0][1], frustum[2][1]))
                    tracks[object_name][frame_num][track_id]['position_radar'] = [global_x, global_y]

        return per_frame_frustums, per_frame_calib
