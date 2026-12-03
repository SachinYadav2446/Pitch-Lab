import numpy as np
import cv2


class ViewTransformer:
    PITCH_LENGTH = 105.0
    PITCH_WIDTH = 68.0

    def __init__(self, frame_w=1920, frame_h=1080):
        scale_x = frame_w / 1920.0
        scale_y = frame_h / 1080.0

        # Scale the DFL Bundesliga broadcast perspective trapezoid proportionally to any video resolution
        self.pixel_vertices = np.array([
            [110 * scale_x, 1035 * scale_y],
            [265 * scale_x, 275 * scale_y],
            [910 * scale_x, 260 * scale_y],
            [1640 * scale_x, 915 * scale_y]
        ], dtype=np.float32)

        # Map the visible ~40m broadcast window onto standard 105m x 68m FIFA pitch coordinates
        # (centered around midfield 22m -> 66m so radar dots align with the broadcast camera FOV)
        self.target_vertices = np.array([
            [22.0, 65.0],
            [26.0, 5.0],
            [62.0, 5.0],
            [66.0, 65.0]
        ], dtype=np.float32)

        self.perspective_transformer = cv2.getPerspectiveTransform(self.pixel_vertices, self.target_vertices)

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

    def get_camera_frustum(self, pan_offset_x=0.0):
        # [TL, TR, BR, BL] in pitch meters
        tl = [float(np.clip(self.target_vertices[1][0] + pan_offset_x, 0.0, self.PITCH_LENGTH)), float(self.target_vertices[1][1])]
        tr = [float(np.clip(self.target_vertices[2][0] + pan_offset_x, 0.0, self.PITCH_LENGTH)), float(self.target_vertices[2][1])]
        br = [float(np.clip(self.target_vertices[3][0] + pan_offset_x, 0.0, self.PITCH_LENGTH)), float(self.target_vertices[3][1])]
        bl = [float(np.clip(self.target_vertices[0][0] + pan_offset_x, 0.0, self.PITCH_LENGTH)), float(self.target_vertices[0][1])]
        return [tl, tr, br, bl]

    def add_transformed_position_to_tracks(self, tracks):
        for object_name, object_tracks in tracks.items():
            for frame_num, track in enumerate(object_tracks):
                for track_id, track_info in track.items():
                    position = track_info.get('position_adjusted', track_info.get('position'))
                    if position is None:
                        tracks[object_name][frame_num][track_id]['position_transformed'] = None
                        continue
                    transformed = self.transform_point(position, clamp=True)
                    tracks[object_name][frame_num][track_id]['position_transformed'] = transformed.tolist() if transformed is not None else None
