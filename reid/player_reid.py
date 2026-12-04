import cv2
import numpy as np


class PlayerReIdentifier:
    """
    Appearance + Spatiotemporal Player Re-Identification (Re-ID).
    Merges fragmented ByteTrack IDs when a player is occluded or exits/re-enters the camera frame
    by matching upper/lower body HSV histograms and enforcing temporal non-overlap + physical speed bounds.
    """

    def __init__(self, fps=25.0, sim_threshold=0.78, max_gap_sec=6.0):
        self.fps = fps if fps > 0 else 25.0
        self.sim_threshold = sim_threshold
        self.max_gap_frames = int(round(max_gap_sec * self.fps))

    def _extract_appearance_embedding(self, frame: np.ndarray, bbox: list) -> np.ndarray | None:
        h, w = frame.shape[:2]
        x1 = max(0, min(w - 1, int(bbox[0])))
        y1 = max(0, min(h - 1, int(bbox[1])))
        x2 = max(x1 + 1, min(w, int(bbox[2])))
        y2 = max(y1 + 1, min(h, int(bbox[3])))

        crop = frame[y1:y2, x1:x2]
        ch, cw = crop.shape[:2]
        if ch < 12 or cw < 6:
            return None

        hsv = cv2.cvtColor(crop, cv2.COLOR_BGR2HSV)

        # Split into upper body (jersey: 10%-52%) and lower body (shorts/socks: 52%-88%)
        upper = hsv[int(ch * 0.10):int(ch * 0.52), int(cw * 0.18):int(cw * 0.82)]
        lower = hsv[int(ch * 0.52):int(ch * 0.88), int(cw * 0.18):int(cw * 0.82)]

        if upper.size < 12 or lower.size < 12:
            return None

        hist_u = cv2.calcHist([upper], [0, 1], None, [16, 8], [0, 180, 0, 256]).flatten()
        hist_l = cv2.calcHist([lower], [0, 1], None, [16, 8], [0, 180, 0, 256]).flatten()

        hist_u = hist_u / (np.linalg.norm(hist_u) + 1e-6)
        hist_l = hist_l / (np.linalg.norm(hist_l) + 1e-6)

        # Weight jersey slightly higher (0.65) than shorts (0.35)
        emb = np.concatenate([hist_u * 0.65, hist_l * 0.35])
        emb = emb / (np.linalg.norm(emb) + 1e-6)
        return emb

    def reidentify_tracks(self, frames: list, player_tracks: list) -> tuple:
        """
        Scans player_tracks across all frames, builds per-ID lifespans & appearance embeddings,
        and merges broken tracklets belonging to the same physical player.
        Returns: (updated_player_tracks, reid_stats_dict)
        """
        track_meta = {}

        for f_idx, frame_dict in enumerate(player_tracks):
            for tid, info in frame_dict.items():
                bbox = info["bbox"]
                cx = (bbox[0] + bbox[2]) / 2.0
                cy = bbox[3]

                if tid not in track_meta:
                    track_meta[tid] = {
                        "id": tid,
                        "start": f_idx,
                        "end": f_idx,
                        "start_pos": (cx, cy),
                        "end_pos": (cx, cy),
                        "frames": [f_idx],
                        "embeddings": []
                    }
                else:
                    track_meta[tid]["end"] = f_idx
                    track_meta[tid]["end_pos"] = (cx, cy)
                    track_meta[tid]["frames"].append(f_idx)

        unique_before = len(track_meta)
        if unique_before <= 1:
            return player_tracks, {"unique_before": unique_before, "unique_after": unique_before, "merges": 0}

        # Sample up to 5 evenly-spaced embeddings per tracklet
        for tid, meta in track_meta.items():
            f_list = meta["frames"]
            sample_indices = np.linspace(0, len(f_list) - 1, min(5, len(f_list)), dtype=int)
            for si in sample_indices:
                fn = f_list[si]
                if fn < len(frames) and tid in player_tracks[fn]:
                    emb = self._extract_appearance_embedding(frames[fn], player_tracks[fn][tid]["bbox"])
                    if emb is not None:
                        meta["embeddings"].append(emb)

            if meta["embeddings"]:
                mean_emb = np.mean(meta["embeddings"], axis=0)
                meta["mean_emb"] = mean_emb / (np.linalg.norm(mean_emb) + 1e-6)
            else:
                meta["mean_emb"] = None

        # Sort tracklets chronologically by start frame
        sorted_ids = sorted(track_meta.keys(), key=lambda k: (track_meta[k]["start"], k))
        id_map = {}  # old_id -> canonical_id

        def resolve_root(x):
            while x in id_map:
                x = id_map[x]
            return x

        # Match each newly appearing tracklet against recently ended canonical tracks
        frame_diag = float(np.hypot(frames[0].shape[1], frames[0].shape[0])) if frames else 1468.0
        merges = 0

        for curr_id in sorted_ids:
            curr = track_meta[curr_id]
            if curr["mean_emb"] is None:
                continue

            best_match = None
            best_score = -1.0

            for prev_id in sorted_ids:
                if prev_id == curr_id:
                    continue
                root_prev = resolve_root(prev_id)
                prev = track_meta[root_prev]

                # Must be strictly non-overlapping in time (prev ended before curr started)
                gap = curr["start"] - prev["end"]
                if gap <= 0 or gap > self.max_gap_frames:
                    continue
                if prev["mean_emb"] is None:
                    continue

                # Physical plausibility check in pixels (max ~22% of frame diagonal per second)
                px_dist = float(np.hypot(curr["start_pos"][0] - prev["end_pos"][0], curr["start_pos"][1] - prev["end_pos"][1]))
                max_allowed_px = max(90.0, (gap / self.fps) * (frame_diag * 0.25))
                if px_dist > max_allowed_px:
                    continue

                # Appearance cosine similarity
                app_sim = float(np.dot(curr["mean_emb"], prev["mean_emb"]))
                if app_sim >= self.sim_threshold:
                    # Combined score favoring high appearance similarity + closer spatial gap
                    spatial_bonus = max(0.0, 1.0 - (px_dist / max_allowed_px)) * 0.12
                    score = app_sim + spatial_bonus
                    if score > best_score:
                        best_score = score
                        best_match = root_prev

            if best_match is not None:
                id_map[curr_id] = best_match
                # Extend canonical tracklet end frame & position
                track_meta[best_match]["end"] = max(track_meta[best_match]["end"], curr["end"])
                track_meta[best_match]["end_pos"] = curr["end_pos"]
                merges += 1

        if merges == 0:
            return player_tracks, {"unique_before": unique_before, "unique_after": unique_before, "merges": 0}

        # Remap IDs across all frames cleanly (keeping the detection if no collision)
        remapped_tracks = []
        for f_dict in player_tracks:
            new_dict = {}
            for tid, info in f_dict.items():
                canonical_id = resolve_root(tid)
                if canonical_id not in new_dict:
                    new_dict[canonical_id] = info
            remapped_tracks.append(new_dict)

        unique_after = len({resolve_root(tid) for tid in track_meta.keys()})
        return remapped_tracks, {
            "unique_before": unique_before,
            "unique_after": unique_after,
            "merges": merges
        }
