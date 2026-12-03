import numpy as np
from sklearn.cluster import KMeans


class TeamAssigner:
    def __init__(self):
        self.team_colors = {1: np.array([217, 4, 41]), 2: np.array([29, 53, 87])}
        self.player_team_dict = {}
        self.kmeans = None

    def get_clustering_model(self, image):
        image_2d = image.reshape(-1, 3)
        kmeans = KMeans(n_clusters=2, init="k-means++", n_init=1, random_state=42)
        kmeans.fit(image_2d)
        return kmeans

    def get_player_color(self, frame, bbox):
        h, w = frame.shape[:2]
        x1 = max(0, min(w - 1, int(bbox[0])))
        y1 = max(0, min(h - 1, int(bbox[1])))
        x2 = max(x1 + 1, min(w, int(bbox[2])))
        y2 = max(y1 + 1, min(h, int(bbox[3])))

        image = frame[y1:y2, x1:x2]
        top_half_image = image[0:max(1, int(image.shape[0] / 2)), :]
        if top_half_image.size < 6:
            return np.array([128.0, 128.0, 128.0])

        kmeans = self.get_clustering_model(top_half_image)
        labels = kmeans.labels_
        clustered_image = labels.reshape(top_half_image.shape[0], top_half_image.shape[1])

        corner_clusters = [
            clustered_image[0, 0],
            clustered_image[0, -1],
            clustered_image[-1, 0],
            clustered_image[-1, -1]
        ]
        non_player_cluster = max(set(corner_clusters), key=corner_clusters.count)
        player_cluster = 1 - non_player_cluster

        return kmeans.cluster_centers_[player_cluster]

    def assign_team_color(self, frames, player_tracks, sample_every=25):
        player_colors = []
        step = max(1, min(sample_every, max(1, len(frames) // 3)))
        for frame_num in range(0, len(frames), step):
            for _, player_detection in player_tracks[frame_num].items():
                bbox = player_detection["bbox"]
                player_color = self.get_player_color(frames[frame_num], bbox)
                player_colors.append(player_color)

        if len(player_colors) < 2:
            return

        kmeans = KMeans(n_clusters=2, init="k-means++", n_init=10, random_state=0)
        kmeans.fit(player_colors)

        self.kmeans = kmeans
        self.team_colors[1] = kmeans.cluster_centers_[0]
        self.team_colors[2] = kmeans.cluster_centers_[1]

    def get_player_team(self, frame, player_bbox, player_id):
        if player_id in self.player_team_dict:
            return self.player_team_dict[player_id]

        team_id = self.predict_team(frame, player_bbox)
        self.player_team_dict[player_id] = team_id
        return team_id

    def predict_team(self, frame, player_bbox):
        if self.kmeans is None:
            return 1
        player_color = self.get_player_color(frame, player_bbox)
        team_id = self.kmeans.predict(player_color.reshape(1, -1))[0]
        return int(team_id) + 1

    def assign_player_teams(self, frames, player_tracks, sample_every=5):
        if self.kmeans is None:
            return
        votes = {}
        for frame_num, players in enumerate(player_tracks):
            for player_id, track in players.items():
                if frame_num % sample_every != 0 and player_id in votes:
                    continue
                team_id = self.predict_team(frames[frame_num], track['bbox'])
                votes.setdefault(player_id, []).append(team_id)

        for player_id, player_votes in votes.items():
            self.player_team_dict[player_id] = max(set(player_votes), key=player_votes.count)
